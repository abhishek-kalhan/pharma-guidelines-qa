# SOP-002 Fermentation Operating Ranges (SYNTHETIC)

This is an invented example SOP written for a portfolio project. It does not come from any real company and must not be used for real manufacturing decisions. The numbers below are placeholders and will be updated from the good reference batches of the simulated process.

## 1. Purpose

This procedure sets the operating ranges for the critical process parameters (CPPs) of the production fermenter, and says how they are monitored and what to do when a value goes outside its range.

## 2. Scope

This SOP applies to the main production fermentation, from inoculation to harvest, in the 100,000 L fermenter.

## 3. Critical Process Parameters

Each CPP has two limits:

- **Normal range:** where the process should run. Small movements inside this range need no action.
- **Action limit:** if a value goes past this limit, a deviation must be raised under SOP-001.

| Parameter | Normal range | Action limit |
|---|---|---|
| Temperature | 24.5 to 25.5 °C | below 24.0 °C or above 26.0 °C |
| pH | 6.40 to 6.60 | below 6.30 or above 6.70 |
| Dissolved oxygen | 30% of saturation or higher | below 20% of saturation |
| Substrate feed rate | within 10% of the feed profile | more than 20% away from the feed profile |
| Aeration rate | 0.8 to 1.2 vvm | below 0.6 vvm or above 1.4 vvm |

vvm means volume of air per volume of broth per minute.

## 4. Monitoring

- Temperature, pH, dissolved oxygen, feed rate and aeration are measured online and logged every minute by the control system.
- Operators review the trends at least every 2 hours and sign the shift log.
- An offline pH sample is taken every 8 hours to check the online probe. If the two differ by more than 0.10 pH units, the probe must be recalibrated before the next sample.
- Biomass and product concentration are measured from offline samples every 12 hours.

## 5. Out-of-Range Response

1. If a value leaves the normal range but stays inside the action limit, the operator adjusts the process, notes the event in the shift log and informs the supervisor. No deviation is needed.
2. If a value goes past an action limit, the operator informs the supervisor at once and raises a deviation under SOP-001.
3. If a value stays outside its normal range for more than 30 minutes, it must be treated as a deviation, even if it never reaches the action limit.
4. Alarms must never be silenced without a note of the reason in the shift log.

## 6. Responsibilities

- **Operators** monitor the CPPs, respond to alarms and record events.
- **The production supervisor** decides on process adjustments and raises deviations.
- **Quality Assurance (QA)** approves any change to these ranges.

## 7. Related Documents

- SOP-001 Deviation Investigation (SYNTHETIC)
- SOP-003 Batch Record Review (SYNTHETIC)
