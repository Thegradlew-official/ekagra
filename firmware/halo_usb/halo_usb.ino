// Neurobooster Halo - USB cable test (no Wi-Fi)
// Sends the BioAmp EXG Pill signal to the PC, 250 samples per second, one number per line.
// Wiring: Pill VCC -> 3V3, GND -> GND, OUT -> GPIO4
// Board: ESP32S3 Dev Module. Close Serial Monitor before opening halo_dashboard.html (Chrome/Edge).

const int EEG_PIN = 4;
const int FS = 250;

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  analogSetPinAttenuation(EEG_PIN, ADC_11db);
}

void loop() {
  static uint32_t next = micros();
  if ((int32_t)(micros() - next) >= 0) {
    next += 1000000 / FS;
    uint32_t s = 0;
    for (int i = 0; i < 4; i++) s += analogRead(EEG_PIN);   // average 4 reads
    Serial.println(s >> 2);                                 // 0..4095
  }
}
