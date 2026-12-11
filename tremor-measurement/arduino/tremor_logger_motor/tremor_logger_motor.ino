/*
  tremor_logger_motor.ino
  Tremor Measurement project - BME 4980W

  WHAT THIS DOES
    1. Pulses the vibration motor on and off at a "tremor" frequency
       (for example 5 times per second = 5 Hz) to simulate a tremor.
    2. At the same time, records the IMU 100 times per second and prints
       each reading as one CSV line, so Python can analyze it.

  HARDWARE (Arduino Due)
    BNO085 IMU            -> SDA1 / SCL1   (second I2C port = "Wire1")
    DRV2605L motor driver -> SDA  / SCL    (main I2C port   = "Wire")
    Vibration motor       -> motor + / - terminals on the DRV2605L
    Plug the USB cable into the Due's "Programming Port".

  LIBRARIES (Arduino IDE > Tools > Manage Libraries)
    "Adafruit BNO08x"  and  "Adafruit DRV2605 Library"

  CHANGING THE MOTOR WHILE IT RUNS (no re-uploading needed)
    Open the Serial Monitor (115200 baud), type a command, press Enter:
      f5     -> pulse at 5 Hz       (f9 -> 9 Hz, f7.5 -> 7.5 Hz, etc.)
      s127   -> strength, 0 (off) to 127 (strongest)
      d50    -> % of each pulse the motor is ON (50 = half on, half off)
      c      -> motor ON continuously (no pulsing, just buzzing)
      x      -> motor OFF
    The Arduino replies with a "#" line confirming the new setting.

  OUTPUT (one line per reading)
    t_ms,ax,ay,az,gx,gy,gz,motor
      t_ms      = time since start (milliseconds)
      ax,ay,az  = acceleration without gravity (m/s^2)
      gx,gy,gz  = rotation speed (rad/s)
      motor     = 1 if the motor was ON at that moment, 0 if OFF
*/

#include <Wire.h>
#include <Adafruit_BNO08x.h>
#include <Adafruit_DRV2605.h>

// ===================== SETTINGS YOU CAN CHANGE =====================
const uint32_t SAMPLE_RATE_HZ = 100;   // IMU readings per second
float tremorHz      = 5.0;             // motor pulses per second at startup
int   motorStrength = 127;             // 0 to 127
int   dutyPercent   = 50;              // % of each pulse the motor is ON
bool  motorEnabled  = false;           // start with motor OFF (type f5 to start)
// ===================================================================

const uint32_t REPORT_INTERVAL_US = 1000000UL / SAMPLE_RATE_HZ;

Adafruit_BNO08x  bno08x(-1);   // -1 = no reset pin
Adafruit_DRV2605 drv;
sh2_SensorValue_t sensorValue;

float gx = 0, gy = 0, gz = 0;  // newest gyro reading
unsigned long startMs = 0;
bool continuousMode = false;   // true after the "c" command
bool motorIsOn = false;        // what the motor is doing right now
String command = "";           // text typed in the Serial Monitor

// ---------- IMU ----------

// Turn on the two IMU readings we want
void setReports() {
  if (!bno08x.enableReport(SH2_LINEAR_ACCELERATION, REPORT_INTERVAL_US))
    Serial.println("# ERROR: could not enable linear acceleration");
  if (!bno08x.enableReport(SH2_GYROSCOPE_CALIBRATED, REPORT_INTERVAL_US))
    Serial.println("# ERROR: could not enable gyroscope");
}

// Try to connect to the IMU several times. (The BNO085 is sometimes not
// ready right after power-up, so one try isn't always enough.)
bool startIMU() {
  for (int attempt = 1; attempt <= 10; attempt++) {
    if (bno08x.begin_I2C(BNO08x_I2CADDR_DEFAULT, &Wire1)) return true;
    Serial.print("# IMU not found, retrying... attempt ");
    Serial.println(attempt);
    delay(500);
  }
  return false;
}

// ---------- MOTOR ----------

void setMotor(bool on) {
  if (on == motorIsOn) return;                 // nothing to change
  drv.setRealtimeValue(on ? motorStrength : 0);
  motorIsOn = on;
}

// Decide whether the motor should be ON or OFF right now
void updateMotor() {
  if (!motorEnabled)  { setMotor(false); return; }
  if (continuousMode) { setMotor(true);  return; }

  // One pulse lasts (1000 / tremorHz) milliseconds.
  // The motor is ON for the first dutyPercent% of it, then OFF.
  unsigned long periodMs = (unsigned long)(1000.0 / tremorHz);
  unsigned long onMs = periodMs * dutyPercent / 100;
  setMotor((millis() % periodMs) < onMs);
}

// ---------- COMMANDS FROM THE SERIAL MONITOR ----------

void printSettings() {
  Serial.print("# motor ");
  if (!motorEnabled)        Serial.print("OFF");
  else if (continuousMode)  Serial.print("CONTINUOUS");
  else { Serial.print("PULSING at "); Serial.print(tremorHz, 2); Serial.print(" Hz"); }
  Serial.print(", strength "); Serial.print(motorStrength);
  Serial.print(", duty ");     Serial.print(dutyPercent); Serial.println("%");
}

void handleCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;
  char letter = cmd.charAt(0);
  float value = cmd.substring(1).toFloat();

  if (letter == 'f' && value >= 0.5 && value <= 20) {
    tremorHz = value; motorEnabled = true; continuousMode = false;
  } else if (letter == 's' && value >= 0 && value <= 127) {
    motorStrength = (int)value;
    if (motorIsOn) drv.setRealtimeValue(motorStrength);
  } else if (letter == 'd' && value >= 5 && value <= 95) {
    dutyPercent = (int)value;
  } else if (letter == 'c') {
    motorEnabled = true; continuousMode = true;
  } else if (letter == 'x') {
    motorEnabled = false;
  } else {
    Serial.println("# unknown command. Use f5, s127, d50, c, or x");
    return;
  }
  printSettings();
}

// Read typed characters one at a time, so the IMU never has to wait
void checkForCommands() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { handleCommand(command); command = ""; }
    else command += c;
  }
}

// ---------- SETUP: runs once ----------

void setup() {
  Serial.begin(115200);
  while (!Serial) delay(10);
  Serial.println("# Tremor logger + motor starting...");

  // Motor driver (main I2C port)
  if (!drv.begin(&Wire)) {
    Serial.println("# ERROR: DRV2605L motor driver not found. Check SDA/SCL wiring.");
    while (1) delay(10);
  }
  drv.useERM();                          // our motor is a spinning (ERM) disc
  drv.selectLibrary(1);
  drv.setMode(DRV2605_MODE_REALTIME);    // lets us switch the motor on/off directly
  drv.setRealtimeValue(0);               // start OFF
  Serial.println("# DRV2605L found");

  // IMU (second I2C port)
  if (!startIMU()) {
    Serial.println("# ERROR: BNO085 not found. Check SDA1/SCL1 wiring.");
    while (1) delay(10);
  }
  Serial.println("# BNO085 found");
  setReports();

  printSettings();
  Serial.println("# Type f5 to start the motor at 5 Hz, x to stop");
  Serial.println("t_ms,ax,ay,az,gx,gy,gz,motor");
  startMs = millis();
}

// ---------- LOOP: runs over and over ----------

void loop() {
  checkForCommands();
  updateMotor();

  if (bno08x.wasReset()) {
    Serial.println("# IMU was reset, turning readings back on");
    setReports();
  }

  if (!bno08x.getSensorEvent(&sensorValue)) return;   // no new reading yet

  switch (sensorValue.sensorId) {
    case SH2_GYROSCOPE_CALIBRATED:          // just remember the newest gyro values
      gx = sensorValue.un.gyroscope.x;
      gy = sensorValue.un.gyroscope.y;
      gz = sensorValue.un.gyroscope.z;
      break;

    case SH2_LINEAR_ACCELERATION:           // each acceleration reading = one CSV line
      Serial.print(millis() - startMs); Serial.print(',');
      Serial.print(sensorValue.un.linearAcceleration.x, 4); Serial.print(',');
      Serial.print(sensorValue.un.linearAcceleration.y, 4); Serial.print(',');
      Serial.print(sensorValue.un.linearAcceleration.z, 4); Serial.print(',');
      Serial.print(gx, 4); Serial.print(',');
      Serial.print(gy, 4); Serial.print(',');
      Serial.print(gz, 4); Serial.print(',');
      Serial.println(motorIsOn ? 1 : 0);
      break;
  }
}
