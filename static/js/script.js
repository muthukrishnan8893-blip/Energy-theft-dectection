console.log('AI Energy Theft app loaded');

const themeToggle = document.querySelector('.theme-toggle');
if (themeToggle) {
	const darkMode = localStorage.getItem('gridguard-theme') === 'dark';
	document.body.classList.toggle('dark-mode', darkMode);
	themeToggle.addEventListener('click', () => {
		const enabled = document.body.classList.toggle('dark-mode');
		localStorage.setItem('gridguard-theme', enabled ? 'dark' : 'light');
		themeToggle.innerHTML = enabled ? '<i class="bi bi-sun"></i> Light' : '<i class="bi bi-moon-stars"></i> Dark';
	});
	if (darkMode) themeToggle.innerHTML = '<i class="bi bi-sun"></i> Light';
}

const predictionChart = document.getElementById('predictionChart');
if (predictionChart && window.Chart) {
	const theftConfidence = Number(predictionChart.dataset.confidence || 0);
	const riskDialPlugin = {
		id: 'riskDialCenter',
		afterDraw(chart) {
			const { ctx, chartArea } = chart;
			const x = (chartArea.left + chartArea.right) / 2;
			const y = (chartArea.top + chartArea.bottom) / 2 + 12;
			ctx.save();
			ctx.textAlign = 'center';
			ctx.fillStyle = '#102a43';
			ctx.font = '700 24px Space Grotesk, sans-serif';
			ctx.fillText(`${theftConfidence.toFixed(1)}%`, x, y);
			ctx.fillStyle = '#668092';
			ctx.font = '600 10px Manrope, sans-serif';
			ctx.fillText('THEFT RISK', x, y + 18);
			ctx.restore();
		}
	};
	new Chart(predictionChart, {
		type: 'doughnut',
		data: {
			labels: ['Potential theft', 'Normal'],
			datasets: [{
				data: [theftConfidence, 100 - theftConfidence],
				backgroundColor: ['#ef617d', '#19b7a9'],
				borderColor: '#ffffff',
				borderWidth: 5,
				hoverOffset: 8
			}]
		},
		plugins: [riskDialPlugin],
		options: {
			responsive: true,
			maintainAspectRatio: false,
			cutout: '70%',
			rotation: -90,
			circumference: 360,
			plugins: {
				legend: { position: 'bottom', labels: { usePointStyle: true, pointStyle: 'circle', color: '#496579', padding: 18, font: { family: 'Manrope' } } },
				tooltip: { callbacks: { label: (context) => `${context.label}: ${Number(context.raw).toFixed(1)}%` } }
			},
		}
	});
}

const dashboardData = document.getElementById('dashboard-data');
if (dashboardData && window.Chart) {
	const data = JSON.parse(dashboardData.textContent);
	const stats = data.stats || {};
	const preds = data.preds || [];
	const analytics = data.analytics || {};
	const normal = stats.normal || 0;
	const theft = stats.theft || 0;
	new Chart(document.getElementById('chart1'), {
		type: 'doughnut',
		data: { labels: ['Normal', 'Potential Theft'], datasets: [{ data: [normal, theft], backgroundColor: ['#4ade80', '#fb7185'], borderWidth: 0 }] },
		options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: '#607089', padding: 18 } } } }
	});
	const labels = preds.slice(0, 20).map((row) => `#${row[0]}`);
	const values = preds.slice(0, 20).map((row) => row[8] === 'Normal' ? 0 : 1);
	new Chart(document.getElementById('chart2'), {
		type: 'bar',
		data: { labels, datasets: [{ label: 'Recent predictions', data: values, backgroundColor: '#67e8f9' }] },
		options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { labels: { color: '#607089' } } }, scales: { x: { ticks: { color: '#607089' } }, y: { beginAtZero: true, max: 1, ticks: { stepSize: 1, color: '#607089' } } } }
	});
	const chartDefaults = { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } };
	new Chart(document.getElementById('trendChart'), { type: 'line', data: { labels: Object.keys(analytics.daily || {}), datasets: [{ data: Object.values(analytics.daily || {}), borderColor: '#087e8b', backgroundColor: 'rgba(8,126,139,0.12)', fill: true, tension: 0.35, pointRadius: 3 }] }, options: { ...chartDefaults, scales: { x: { ticks: { color: '#668092', maxTicksLimit: 6 } }, y: { beginAtZero: true, ticks: { color: '#668092', precision: 0 } } } } });
	new Chart(document.getElementById('consumerChart'), { type: 'doughnut', data: { labels: Object.keys(analytics.consumers || {}), datasets: [{ data: Object.values(analytics.consumers || {}), backgroundColor: ['#087e8b', '#d98a00', '#ef617d'], borderWidth: 4, borderColor: '#fff' }] }, options: { ...chartDefaults, cutout: '64%', plugins: { legend: { display: true, position: 'bottom', labels: { color: '#668092', usePointStyle: true, padding: 12 } } } } });
	new Chart(document.getElementById('areaChart'), { type: 'bar', data: { labels: Object.keys(analytics.areas || {}), datasets: [{ data: Object.values(analytics.areas || {}), backgroundColor: ['#1677b8', '#087e8b', '#d98a00', '#c94c4c', '#16866b'], borderRadius: 5, barThickness: 22 }] }, options: { ...chartDefaults, scales: { x: { ticks: { color: '#668092' } }, y: { beginAtZero: true, ticks: { color: '#668092', precision: 0 } } } } });
}

const riskMap = document.getElementById('riskMap');
if (riskMap && window.L && dashboardData) {
	const mapData = JSON.parse(dashboardData.textContent).analytics || {};
	const areaCoordinates = {
		'Central Feeder': [11.0168, 76.9558],
		'North Zone': [11.1000, 76.9700],
		'South Zone': [10.9300, 76.9500],
		'East Zone': [11.0200, 77.0300],
		'West Zone': [11.0300, 76.8800]
	};
	const map = L.map(riskMap, { zoomControl: true, attributionControl: true }).setView([11.0168, 76.9558], 11);
	L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: '&copy; OpenStreetMap contributors' }).addTo(map);
	const maxIncidents = Math.max(...Object.values(mapData.areas || {}), 1);
	Object.entries(mapData.areas || {}).forEach(([area, count]) => {
		const coordinates = areaCoordinates[area] || areaCoordinates['Central Feeder'];
		const radius = 100 + (count / maxIncidents) * 220;
		L.circle(coordinates, { radius, color: '#e5536f', fillColor: '#e5536f', fillOpacity: 0.16, weight: 1 }).addTo(map);
		L.circleMarker(coordinates, { radius: 7 + (count / maxIncidents) * 9, color: '#8f1d38', fillColor: '#e5536f', fillOpacity: 0.95, weight: 2 }).addTo(map).bindPopup(`<strong>${area}</strong><br>${count} potential theft case${count === 1 ? '' : 's'}`);
	});
	window.setTimeout(() => map.invalidateSize(), 250);
}

const resultAlert = document.getElementById('result-alert');
if (resultAlert?.dataset.theft === 'true') {
	const alertButton = document.querySelector('.alert-replay');
	const playTheftAlert = () => {
		const AudioContext = window.AudioContext || window.webkitAudioContext;
		if (!AudioContext) return;
		const audioContext = new AudioContext();
		const now = audioContext.currentTime;
		const masterGain = audioContext.createGain();
		masterGain.gain.value = 1.8;
		masterGain.connect(audioContext.destination);
		[0, 0.24, 0.48, 0.72, 0.96, 1.2].forEach((offset, index) => {
			const oscillator = audioContext.createOscillator();
			const gain = audioContext.createGain();
			oscillator.type = 'sawtooth';
			oscillator.frequency.value = index % 2 === 0 ? 740 : 1040;
			gain.gain.setValueAtTime(0.0001, now + offset);
			gain.gain.exponentialRampToValueAtTime(0.28, now + offset + 0.025);
			gain.gain.exponentialRampToValueAtTime(0.0001, now + offset + 0.19);
			oscillator.connect(gain).connect(masterGain);
			oscillator.start(now + offset);
			oscillator.stop(now + offset + 0.21);
		});
		if (navigator.vibrate) navigator.vibrate([180, 90, 180, 90, 180]);
		window.setTimeout(() => audioContext.close(), 1700);
	};
	window.setTimeout(() => {
		playTheftAlert();
		resultAlert.classList.add('alert-active');
	}, 250);
	alertButton?.addEventListener('click', playTheftAlert);
}
