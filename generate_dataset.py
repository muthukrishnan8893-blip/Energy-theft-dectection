import csv
import random
import math
import sys
from datetime import datetime, timedelta

# Generates a realistic electricity consumption dataset with normal and theft patterns
# Writes dataset.csv in project root

OUTPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dataset.csv')
N = 2000

consumer_types = ['Residential', 'Commercial', 'Industrial']

random.seed(42)

headers = ['Voltage','Current','Power','Energy_Consumed','Hour','Day','Consumer_Type','Status']

rows = []
start_date = datetime(2022,1,1)

for i in range(N):
    # pick consumer type
    ctype = random.choices(consumer_types, weights=[0.7,0.2,0.1])[0]
    # base voltage around 230 with small fluctuations
    voltage = round(random.normalvariate(230, 3),2)
    # hour and day
    hour = random.randint(0,23)
    day = random.randint(1,28)

    # base consumption depending on type and hour
    if ctype == 'Residential':
        # higher usage in morning and evening
        base_current = 0.5 + (0.2 if 6 <= hour <=9 else 0) + (0.6 if 18 <= hour <=22 else 0)
        base_current += random.uniform(0,2)
    elif ctype == 'Commercial':
        base_current = 5 + (2 if 9 <= hour <=17 else -1) + random.uniform(0,3)
    else:  # Industrial
        base_current = 10 + random.uniform(0,5)

    # compute power and energy - reasonable physics: P=V*I
    current = max(0.05, round(base_current,2))
    power = round(voltage * current,2)
    # energy consumed in kWh per hour (approx): power (W) * 1 hour /1000
    energy = round(power/1000.0 + random.uniform(-0.5,0.5),3)
    if energy < 0.01:
        energy = round(random.uniform(0.01,0.2),3)

    status = 0

    # introduce theft patterns for ~7% of records
    if random.random() < 0.07:
        status = 1
        # theft patterns: sudden drops or spikes, mismatched energy vs power
        pattern = random.choice(['drop','spike','mismatch','offpeak_use'])
        if pattern == 'drop':
            # Current artificially lowered
            current = round(current * random.uniform(0.1,0.5),2)
            power = round(voltage * current,2)
            energy = round(power/1000.0 + random.uniform(-0.2,0.2),3)
        elif pattern == 'spike':
            current = round(current * random.uniform(1.5,3.0)+random.uniform(0,5),2)
            power = round(voltage * current,2)
            energy = round(power/1000.0 + random.uniform(-0.2,0.2),3)
        elif pattern == 'mismatch':
            # energy lower than expected for power
            energy = max(0.01, round((power/1000.0) * random.uniform(0.1,0.4),3))
        else:
            # suspicious usage during odd hours
            hour = random.choice([0,1,2,3,4])
            current = round(current * random.uniform(0.3,2.0),2)
            power = round(voltage * current,2)
            energy = round(power/1000.0 + random.uniform(-0.3,0.3),3)

    rows.append([voltage,current,power,energy,hour,day,ctype,status])

with open(OUTPUT, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers)
    writer.writerows(rows)

print(f"Generated {N} records into {OUTPUT}")
