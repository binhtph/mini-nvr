#!/usr/bin/env python3
from pathlib import Path
from tempfile import TemporaryDirectory
from server import cpu_temperature
with TemporaryDirectory() as root:
    root=Path(root); thermal=root/'thermal'; hwmon=root/'hwmon';thermal.mkdir();hwmon.mkdir()
    def sensor(i,label,value):
        z=thermal/f'thermal_zone{i}';z.mkdir();(z/'type').write_text(label);(z/'temp').write_text(value);return z
    assert cpu_temperature(thermal,hwmon) is None
    sensor(0,'gpu-thermal','89000');sensor(1,'nvme','53000');assert cpu_temperature(thermal,hwmon) is None
    sensor(2,'soc-thermal','61000');assert cpu_temperature(thermal,hwmon)=={'celsius':61.0,'sensor':'soc-thermal','kind':'soc'}
    sensor(3,'cpu-thermal','52500');assert cpu_temperature(thermal,hwmon)['celsius']==52.5
    sensor(4,'cpu-big','74000');sensor(5,'cpu-bad','NaN');sensor(6,'cpu-bad','999999');sensor(7,'cpu-bad','garbled');assert cpu_temperature(thermal,hwmon)['celsius']==74
    h=hwmon/'hwmon0';h.mkdir();(h/'name').write_text('coretemp');(h/'temp1_label').write_text('Package id 0');(h/'temp1_input').write_text('81000');assert cpu_temperature(thermal,hwmon)=={'celsius':81.0,'sensor':'coretemp / Package id 0','kind':'cpu'}
    (h/'temp1_input').unlink();assert cpu_temperature(thermal,hwmon)['celsius']==74
print('PASS temperature: ARM CPU/SoC, x86 hwmon, hottest CPU, ignored GPU/storage, invalid/missing, fallback; simulated sysfs')
