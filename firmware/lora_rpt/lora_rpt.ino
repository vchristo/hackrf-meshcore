#include <SPI.h>
#include <LoRa.h>
#include <Crypto.h>
#include <AES.h>
#include <SHA256.h>
#include "mesh_status.h"
#include "status_key.h"


void statusMAC(const uint8_t* key,
               const uint8_t* data,
               uint8_t len,
               uint8_t* mac) {
  SHA256 sha;
  sha.resetHMAC(key, 32);
  sha.update(data, len);
  sha.finalizeHMAC(key, 32, mac, 2);
}

void statusCrypt(const uint8_t* key,
                 uint8_t* data,
                 uint8_t len,
                 bool encrypt) {
  AESSmall128 aes;
  aes.setKey(key, 16);

  for (uint8_t i = 0; i < len; i += 16) {
    if (encrypt)
      aes.encryptBlock(data + i, data + i);
    else
      aes.decryptBlock(data + i, data + i);
  }

  aes.clear();
}


#define LORA_CS   8
#define LORA_RST  4
#define LORA_IRQ  7

#define CACHE_SIZE 32
#define CACHE_TIME 120000UL
#define MAX_HOPS 32

// Identificador experimental do repetidor
const uint8_t nodeID[3] = {0xE5, 0x1C, 0x73};

uint8_t packet[255];

uint32_t hashes[CACHE_SIZE];
uint32_t times[CACHE_SIZE];
uint8_t cachePos = 0;


uint32_t nextTX = 0;

struct RepeaterCounters {
  uint32_t received;
  uint32_t transmitted;
  uint32_t duplicates;
  uint32_t loops;
  uint32_t ignored;
  uint32_t queueFull;
  uint32_t expired;
  uint32_t txErrors;
  uint32_t txAirMs;
  uint16_t batteryMv;
  int16_t lastRssi;
  int16_t lastSnr;
};

RepeaterCounters stats = {};



uint32_t lastStatusTimestamp = 0;
void fillMeshStatus(MeshStatus &out);



#define QUEUE_SIZE 2
#define QUEUE_TIMEOUT 10000UL

struct PendingPacket {
  uint8_t data[255];
  uint8_t len;
  uint32_t hash;
  uint32_t created;
  uint32_t due;
  bool active;
};

PendingPacket queue[QUEUE_SIZE];

bool pendingHash(uint32_t hash) {
  for (uint8_t i = 0; i < QUEUE_SIZE; i++) {
    if (queue[i].active && queue[i].hash == hash)
      return true;
  }
  return false;
}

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

void processQueue() {
  uint32_t now = millis();

  for (uint8_t i = 0; i < QUEUE_SIZE; i++) {
    if (queue[i].active &&
        now - queue[i].created >= QUEUE_TIMEOUT) {
      queue[i].active = false;
      Serial.println(F("FILA: EXPIRADO"));
  stats.expired++;
    }
  }

  if ((int32_t)(now - nextTX) < 0)
    return;

  int selected = -1;

  for (uint8_t i = 0; i < QUEUE_SIZE; i++) {
    if (!queue[i].active ||
        (int32_t)(now - queue[i].due) < 0)
      continue;

    if (selected < 0 ||
        now - queue[i].created >
        now - queue[selected].created)
      selected = i;
  }

  if (selected < 0) return;

  PendingPacket &q = queue[selected];

  digitalWrite(LED_BUILTIN, HIGH);

  LoRa.idle();
  LoRa.beginPacket();
  LoRa.write(q.data, q.len);

  uint32_t start = millis();
  int result = LoRa.endPacket();
  uint32_t airtime = millis() - start;

  nextTX = millis() + airtime * 10UL;
  stats.txAirMs += airtime;

  LoRa.receive();
  digitalWrite(LED_BUILTIN, LOW);

  if (result == 1) {
    remember(q.hash);
  stats.transmitted++;
    Serial.print(F("RETRANSMITIDO | Saltos: "));
    Serial.println(q.data[1] & 0x3F);
  } else {
    Serial.println(F("ERRO TX"));
  stats.txErrors++;
  }

  q.active = false;
}

void reportBattery() {
  static uint32_t last = 0;

  if (millis() - last < 60000UL) return;
  last = millis();

  DDRB |= _BV(PB0);
  PORTB |= _BV(PB0);

  pinMode(A9, INPUT);
  uint16_t raw = analogRead(A9);

  float voltage = raw * 4.30f / 1024.0f;
  stats.batteryMv = (uint32_t)raw * 4300UL / 1024UL;

  Serial.print(F("BATERIA: "));
  Serial.print(voltage, 2);
  Serial.print(F(" V | ADC: "));
  Serial.println(raw);
}




void fillMeshStatus(MeshStatus &out) {
  memset(&out, 0, sizeof(out));

  DDRB |= _BV(PB0);
  PORTB |= _BV(PB0);
  pinMode(A9, INPUT);

  stats.batteryMv =
    (uint32_t)analogRead(A9) * 4300UL / 1024UL;

  out.batt_milli_volts = stats.batteryMv;

  for (uint8_t i = 0; i < QUEUE_SIZE; i++) {
    if (queue[i].active)
      out.curr_tx_queue_len++;
  }

  out.noise_floor = -32768;
  out.last_rssi = stats.lastRssi;
  out.last_snr = stats.lastSnr;

  out.n_packets_recv = stats.received;
  out.n_packets_sent = stats.transmitted;
  out.total_air_time_secs = stats.txAirMs / 1000UL;
  out.total_up_time_secs = millis() / 1000UL;

  out.n_sent_flood = stats.transmitted;
  out.n_flood_dups = stats.duplicates > 65535UL
                   ? 65535U : stats.duplicates;

  out.total_rx_air_time_secs = 0xFFFFFFFFUL;
  out.n_recv_errors = 0xFFFFFFFFUL;
}


bool handleStatusRequest(int len, int offset) {
  // MeshCore REQ, FLOOD, version 0.
  if (packet[0] != 0x01) return false;
  if (len - offset != 20) return false;
  if (packet[offset] != nodeID[0]) return false;
  if (packet[offset + 1] != 0xC1) return false;

  uint8_t mac[2];
  uint8_t *data = packet + offset + 4;

  statusMAC(statusKey, data, 16, mac);

  if ((mac[0] ^ packet[offset + 2]) |
      (mac[1] ^ packet[offset + 3]))
    return false;

  statusCrypt(statusKey, data, 16, false);

  uint32_t timestamp;
  memcpy(&timestamp, data, 4);

  if (data[4] != 0x01 ||
      timestamp <= lastStatusTimestamp)
    return true;

  uint8_t pathLen = packet[1];
  uint8_t pathBytes = offset - 2;

  // Limite combinado do LusoFW.
  if (pathBytes + 60 + 5 > 166)
    return true;

  int slot = -1;
  for (uint8_t i = 0; i < QUEUE_SIZE; i++) {
    if (!queue[i].active) {
      slot = i;
      break;
    }
  }

  if (slot < 0) {
    stats.queueFull++;
    return true;
  }

  PendingPacket &q = queue[slot];

  // PATH + FLOOD.
  q.data[0] = 0x21;
  q.data[1] = pathLen & 0xC0;
  q.data[2] = 0xC1;
  q.data[3] = nodeID[0];

  uint8_t *out = q.data + 6;

  uint8_t plainLen = pathBytes + 62;
  uint8_t encLen = (plainLen + 15) & 0xF0;

  memset(out, 0, encLen);

  out[0] = pathLen;
  memcpy(out + 1, packet + 2, pathBytes);
  out[1 + pathBytes] = 0x01;

  memcpy(out + 2 + pathBytes, &timestamp, 4);

  MeshStatus report;
  fillMeshStatus(report);

  memcpy(out + 6 + pathBytes,
         &report, sizeof(report));

  statusCrypt(statusKey, out, encLen, true);
  statusMAC(statusKey, out, encLen, q.data + 4);

  q.len = encLen + 6;
  q.hash = hashPacket(q.data + 2, q.len - 2);
  q.created = millis();
  q.due = q.created + 300UL;
  q.active = true;

  lastStatusTimestamp = timestamp;

  Serial.println(F("STATUS: RESPOSTA EM FILA"));

  return true;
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
  reportBattery();
  int size = LoRa.parsePacket();

  if (size <= 0) {
    processQueue();
    return;
  }

  int len = 0;

  while (LoRa.available() && len < 255) {
    packet[len++] = LoRa.read();
  }

  int rssi = LoRa.packetRssi();
  float snr = LoRa.packetSnr();
  stats.received++;
  stats.lastRssi = rssi;
  stats.lastSnr = (int16_t)(snr * 4);

  LoRa.receive();

  Serial.print(F("RX: "));
  Serial.print(len);
  Serial.print(F(" bytes | RSSI: "));
  Serial.print(rssi);
  Serial.print(F(" | SNR: "));
  Serial.println(snr);

  if (len < 2) {
    stats.ignored++;
    Serial.println(F("IGNORADO: PACOTE CURTO"));
    return;
  }

  int route = packet[0] & 0x03;

  // Apenas pacotes FLOOD sem transporte
  if (route != 1) {
    stats.ignored++;
    Serial.print(F("IGNORADO: ROUTE="));
    Serial.println(route);
    return;
  }

  int index = 1;

  int hashBytes = (packet[index] >> 6) + 1;
  int hops = packet[index] & 0x3F;

  if (hashBytes > 3) {
    stats.ignored++;
    Serial.print(F("IGNORADO: HASH BYTES="));
    Serial.println(hashBytes);
    return;
  }

  if (hops >= MAX_HOPS) {
    stats.ignored++;
    Serial.print(F("IGNORADO: LIMITE DE SALTOS="));
    Serial.println(hops);
    return;
  }

  int offset = index + 1 + hops * hashBytes;

  if (offset >= len) {
    stats.ignored++;
    Serial.println(F("IGNORADO: OFFSET INVALIDO"));
    return;
  }

  if (len + hashBytes > 255) {
    stats.ignored++;
    Serial.println(F("IGNORADO: PACOTE DEMASIADO GRANDE"));
    return;
  }

  // Verificar se ja passamos pelo caminho
  for (int i = 0; i < hops; i++) {
    if (memcmp(packet + index + 1 +
               i * hashBytes,
               nodeID, hashBytes) == 0) {
      Serial.println(F("LOOP IGNORADO"));
  stats.loops++;
      return;
    }
  }

  if (handleStatusRequest(len, offset)) return;

  uint32_t hash = hashPacket(
    packet + offset, len - offset
  );

  if (alreadySeen(hash) || pendingHash(hash)) {
    Serial.println(F("DUPLICADO IGNORADO"));
  stats.duplicates++;
    return;
  }

  int slot = -1;

  for (uint8_t i = 0; i < QUEUE_SIZE; i++) {
    if (!queue[i].active) {
      slot = i;
      break;
    }
  }

  if (slot < 0) {
    Serial.println(F("FILA CHEIA"));
  stats.queueFull++;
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

  PendingPacket &q = queue[slot];

  memcpy(q.data, packet, len);
  q.len = len;
  q.hash = hash;
  q.created = millis();
  q.due = q.created + random(300, 900);
  q.active = true;

  Serial.println(F("FILA: MENSAGEM PENDENTE"));
}
