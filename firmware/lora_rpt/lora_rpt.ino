#include <SPI.h>
#include <LoRa.h>

#define LORA_CS   8
#define LORA_RST  4
#define LORA_IRQ  7

#define CACHE_SIZE 32
#define CACHE_TIME 120000UL
#define MAX_HOPS 8

// Identificador experimental do repetidor
const uint8_t nodeID[3] = {0xE5, 0x1C, 0x73};

uint8_t packet[255];

uint32_t hashes[CACHE_SIZE];
uint32_t times[CACHE_SIZE];
uint8_t cachePos = 0;

uint32_t nextTX = 0;

uint32_t hashPacket(const uint8_t *p, int len) {
  uint32_t h = 2166136261UL;

  for (int i = 0; i < len; i++) {
    h ^= p[i];
    h *= 16777619UL;
  }

  return h;
}

bool alreadySeen(uint32_t hash) {
  for (int i = 0; i < CACHE_SIZE; i++) {
    if (hashes[i] == hash &&
        millis() - times[i] < CACHE_TIME)
      return true;
  }

  return false;
}

void remember(uint32_t hash) {
  hashes[cachePos] = hash;
  times[cachePos] = millis();
  cachePos = (cachePos + 1) % CACHE_SIZE;
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);

  LoRa.setPins(LORA_CS, LORA_RST, LORA_IRQ);

  if (!LoRa.begin(869618750L)) {
    while (true) {
      Serial.println(F("ERRO: modem LoRa"));
      delay(2000);
    }
  }

  LoRa.setSignalBandwidth(62500);
  LoRa.setSpreadingFactor(7);
  LoRa.setCodingRate4(6);
  LoRa.setSyncWord(0x12);
  LoRa.setPreambleLength(32);
  LoRa.enableCrc();
  LoRa.disableInvertIQ();
  LoRa.setTxPower(10);

  LoRa.receive();

  Serial.println(F("========================"));
  Serial.println(F("MESHCORE REPEATER"));
  Serial.println(F("869.61875 MHz"));
  Serial.println(F("RX ATIVO"));
  Serial.println(F("========================"));
}

void loop() {
  int size = LoRa.parsePacket();

  if (size <= 0) return;

  int len = 0;

  while (LoRa.available() && len < 255) {
    packet[len++] = LoRa.read();
  }

  int rssi = LoRa.packetRssi();
  float snr = LoRa.packetSnr();

  LoRa.receive();

  Serial.print(F("RX: "));
  Serial.print(len);
  Serial.print(F(" bytes | RSSI: "));
  Serial.print(rssi);
  Serial.print(F(" | SNR: "));
  Serial.println(snr);

  if (len < 2) return;

  int route = packet[0] & 0x03;

  // Apenas pacotes FLOOD sem transporte
  if (route != 1) return;

  int index = 1;

  int hashBytes = (packet[index] >> 6) + 1;
  int hops = packet[index] & 0x3F;

  if (hashBytes > 3 || hops >= MAX_HOPS)
    return;

  int offset = index + 1 + hops * hashBytes;

  if (offset >= len || len + hashBytes > 255)
    return;

  // Verificar se ja passamos pelo caminho
  for (int i = 0; i < hops; i++) {
    if (memcmp(packet + index + 1 +
               i * hashBytes,
               nodeID, hashBytes) == 0) {
      Serial.println(F("LOOP IGNORADO"));
      return;
    }
  }

  uint32_t hash = hashPacket(
    packet + offset, len - offset
  );

  if (alreadySeen(hash)) {
    Serial.println(F("DUPLICADO IGNORADO"));
    return;
  }

  // Limitar ocupacao do canal
  if ((int32_t)(millis() - nextTX) < 0) {
    Serial.println(F("TX LIMITADO"));
    return;
  }

  // Abrir espaco para identificador
  memmove(
    packet + offset + hashBytes,
    packet + offset,
    len - offset
  );

  memcpy(packet + offset, nodeID, hashBytes);

  packet[index] =
    (packet[index] & 0xC0) | (hops + 1);

  len += hashBytes;

  remember(hash);

  delay(random(300, 900));

  digitalWrite(LED_BUILTIN, HIGH);

  LoRa.idle();
  LoRa.beginPacket();
  LoRa.write(packet, len);

  uint32_t start = millis();

  int result = LoRa.endPacket();

  uint32_t airtime = millis() - start;

  nextTX = millis() + airtime * 10UL;

  LoRa.receive();

  digitalWrite(LED_BUILTIN, LOW);

  if (result == 1) {
    Serial.print(F("RETRANSMITIDO | Saltos: "));
    Serial.println(hops + 1);
  } else {
    Serial.println(F("ERRO TX"));
  }
}