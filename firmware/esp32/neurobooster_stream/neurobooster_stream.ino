// NeuroBooster ESP32 firmware: samples one EEG channel and streams it over USB serial.
//
// Hardware (reference build, ~INR 2,500):
//   * ESP32 DevKit v1
//   * BioAmp EXG Pill (or any single-channel EEG front-end with 0-3.3 V output)
//   * Gold-cup or gel electrodes (Fp1/Fp2 + reference on earlobe)
//
// Wiring:  EXG OUT -> GPIO34 (ADC1_CH6), EXG VCC -> 3V3, EXG GND -> GND
//
// Output: one integer sample per line at SAMPLE_RATE Hz, centred around 0.
// Lines starting with '#' are metadata and are ignored by the Python SerialSource.
//
// SAFETY: power the board from a laptop on battery or a USB power bank only,
// never from a mains-connected supply while electrodes are on a person.

#include <Arduino.h>

constexpr int EEG_PIN = 34;
constexpr uint32_t SAMPLE_RATE = 256;  // Hz, must match --fs in the Python CLI
constexpr uint32_t BAUD = 115200;
constexpr uint32_t SAMPLE_PERIOD_US = 1000000UL / SAMPLE_RATE;
constexpr int ADC_MID = 2048;  // 12-bit ADC midpoint

uint32_t nextSampleAt = 0;

void setup() {
  Serial.begin(BAUD);
  analogReadResolution(12);
  analogSetPinAttenuation(EEG_PIN, ADC_11db);
  delay(200);
  Serial.printf("# neurobooster-fw v0.1.0 fs=%lu pin=%d\n", SAMPLE_RATE, EEG_PIN);
  nextSampleAt = micros();
}

void loop() {
  const uint32_t now = micros();
  if ((int32_t)(now - nextSampleAt) < 0) {
    return;
  }
  nextSampleAt += SAMPLE_PERIOD_US;

  const int raw = analogRead(EEG_PIN);
  Serial.println(raw - ADC_MID);
}
