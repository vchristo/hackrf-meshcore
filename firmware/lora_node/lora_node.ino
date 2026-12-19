#include <SPI.h>
#include <LoRa.h>
#include <Crypto.h>
#include <AES.h>
#include <SHA256.h>

uint8_t txPacket[255];
uint8_t rxPacket[256];

int txLength = 0;
unsigned long retransmissions = 0;

bool transmitted = false;
String command = "";

AES128 aes;
SHA256 sha;

// Modos de visualizacao
enum DisplayMode {
  MODE_ME,
  MODE_ALL,
  MODE_DEBUG
};

DisplayMode displayMode = MODE_ME;

// Chave publica MeshCore
const uint8_t publicKey[32] = {
  0x8B, 0x33, 0x87, 0xE9,
  0xC5, 0xCD, 0xEA, 0x6A,
  0xC9, 0xE5, 0xED, 0xBA,
  0xA1, 0x15, 0xCD, 0x72
};

void separator() {
  Serial.println(F("================================"));
}

void printHex(uint8_t b) {
  if (b < 16) Serial.print("0");
  Serial.print(b, HEX);
}

// Identificar indice do caminho
int pathIndex(const uint8_t *p, int len) {
  if (len < 2) return -1;

  int route = p[0] & 0x03;
  int index = 1;

  if (route == 0 || route == 3)
    index += 4;

  if (index >= len) return -1;

  return index;
}

// Localizar payload MeshCore
int payloadOffset(const uint8_t *p, int len) {
  int index = pathIndex(p, len);

  if (index < 0) return -1;

  int hashBytes = (p[index] >> 6) + 1;
  int hops = p[index] & 0x3F;

  if (hashBytes > 3) return -1;

  int offset = index + 1 + hops * hashBytes;

  if (offset >= len) return -1;

  return offset;
}

// Carregar mensagem
void loadPacket(String &hex) {
  hex.trim();

  if (!hex.length() ||
      hex.length() % 2 ||
      hex.length() > 510) {
    Serial.println(F("ERRO: HEX invalido"));
    return;
  }

  for (unsigned int i = 0; i < hex.length(); i++) {
    if (!isxdigit(hex[i])) {
      Serial.println(F("ERRO: HEX invalido"));
      return;
    }
  }

  txLength = hex.length() / 2;

  for (int i = 0; i < txLength; i++) {
    char b[3];

    b[0] = hex[i * 2];
    b[1] = hex[i * 2 + 1];
    b[2] = '\0';

    txPacket[i] = strtoul(b, NULL, 16);
  }

  retransmissions = 0;
  transmitted = false;

  separator();

  Serial.print(F("Mensagem carregada: "));
  Serial.print(txLength);
  Serial.println(F(" bytes"));

  Serial.println(F("Escreva TX para transmitir"));

  separator();
}

// Transmitir
void transmit() {
  if (!txLength) {
    Serial.println(F("ERRO: nenhuma mensagem carregada"));
    return;
  }

  retransmissions = 0;

  LoRa.idle();
  LoRa.beginPacket();
  LoRa.write(txPacket, txLength);

  int result = LoRa.endPacket();

  LoRa.receive();

  if (result != 1) {
    transmitted = false;
    Serial.println(F("ERRO na transmissao"));
    return;
  }

  transmitted = true;

  separator();
  Serial.println(F("TX CONCLUIDO"));
  Serial.println(F("A aguardar retransmissoes..."));
  separator();
}

// Identificar nossa mensagem
bool isOurMessage(int rxLength) {
  if (!transmitted) return false;

  if (rxLength < 2 || txLength < 2)
    return false;

  if ((rxPacket[0] & 0xFC) !=
      (txPacket[0] & 0xFC))
    return false;

  int txOffset = payloadOffset(txPacket, txLength);
  int rxOffset = payloadOffset(rxPacket, rxLength);

  if (txOffset < 0 || rxOffset < 0)
    return false;

  int payloadLength = txLength - txOffset;

  if (rxLength - rxOffset != payloadLength)
    return false;

  return memcmp(
    txPacket + txOffset,
    rxPacket + rxOffset,
    payloadLength
  ) == 0;
}

// Procurar texto ignorando maiusculas
bool containsText(const char *text, const char *word) {
  int wordLen = strlen(word);

  while (*text) {
    int i = 0;

    while (i < wordLen &&
           text[i] &&
           tolower((unsigned char)text[i]) ==
           tolower((unsigned char)word[i])) {
      i++;
    }

    if (i == wordLen) return true;

    text++;
  }

  return false;
}

// Mostrar informacoes RF
void showRF(int rssi, float snr, long cfo) {

  Serial.print(F("RSSI: "));
  Serial.print(rssi);
  Serial.println(F(" dBm"));

  Serial.print(F("SNR: "));
  Serial.print(snr);
  Serial.println(F(" dB"));

  Serial.print(F("CFO: "));
  Serial.print(cfo);
  Serial.println(F(" Hz"));
}

// Mostrar caminho
void showPath(int index, int hops, int hashBytes) {

  if (hops == 0) return;

  Serial.print(F("Caminho: "));

  for (int i = 0; i < hops; i++) {

    if (i > 0) Serial.print(F(" -> "));

    for (int j = 0; j < hashBytes; j++) {

      printHex(
        rxPacket[index + 1 +
                 i * hashBytes + j]
      );
    }
  }

  Serial.println();
}

// Desencriptar mensagens Public
void checkPublicMessage(
  int len,
  int rssi,
  float snr,
  long cfo,
  int hops
) {

  if (len < 2) return;

  int type = (rxPacket[0] >> 2) & 0x0F;

  if (type != 5) return;

  int offset = payloadOffset(rxPacket, len);

  if (offset < 0 || len - offset < 19)
    return;

  if (rxPacket[offset] != 0x11)
    return;

  int encOffset = offset + 3;
  int encLength = len - encOffset;

  if (encLength % 16 != 0)
    return;

  // Validar HMAC
  uint8_t mac[2];

  sha.resetHMAC(publicKey, sizeof(publicKey));

  sha.update(
    rxPacket + encOffset,
    encLength
  );

  sha.finalizeHMAC(
    publicKey,
    sizeof(publicKey),
    mac,
    2
  );

  if (memcmp(
        mac,
        rxPacket + offset + 1,
        2
      ) != 0)
    return;

  // Desencriptar AES
  aes.setKey(publicKey, 16);

  uint8_t block[16];

  for (int i = 0; i < encLength; i += 16) {

    aes.decryptBlock(
      block,
      rxPacket + encOffset + i
    );

    memcpy(
      rxPacket + encOffset + i,
      block,
      16
    );
  }

  char *message = (char *)(
    rxPacket + encOffset + 5
  );

  rxPacket[len] = '\0';

  bool forMe =
    containsText(message, "Vitor") ||
    containsText(message, "CT1ESL") ||
    containsText(message, "CT1 ESL");

  // Filtrar apenas no modo ME
  if (displayMode == MODE_ME && !forMe)
    return;

  Serial.println();
  separator();

  if (forMe) {
    Serial.println(F("MENSAGEM PUBLICA PARA TI!"));
  } else {
    Serial.println(F("MENSAGEM PUBLIC"));
  }

  separator();

  Serial.println(message);

  Serial.print(F("Saltos: "));
  Serial.println(hops);

  showRF(rssi, snr, cfo);

  separator();
}

// Receber pacote
void receivePacket() {

  int len = 0;

  while (LoRa.available() && len < 255) {
    rxPacket[len++] = LoRa.read();
  }

  int rssi = LoRa.packetRssi();
  float snr = LoRa.packetSnr();
  long cfo = LoRa.packetFrequencyError();

  LoRa.receive();

  // DEBUG mostra todos os pacotes
  if (displayMode == MODE_DEBUG) {

    Serial.println();
    separator();

    Serial.print(F("Pacote RF recebido: "));
    Serial.print(len);
    Serial.println(F(" bytes"));

    Serial.print(F("HEX: "));

    for (int i = 0; i < len; i++) {
      printHex(rxPacket[i]);
    }

    Serial.println();

    showRF(rssi, snr, cfo);
  }

  if (len < 2) return;

  int index = pathIndex(rxPacket, len);

  if (index < 0) return;

  int hops = rxPacket[index] & 0x3F;
  int hashBytes = (rxPacket[index] >> 6) + 1;

  if (payloadOffset(rxPacket, len) < 0)
    return;

  // Nossa mensagem retransmitida
  if (isOurMessage(len) && hops > 0) {

    retransmissions++;

    Serial.println();
    separator();

    Serial.println(
      F("NOSSA MENSAGEM RETRANSMITIDA!")
    );

    separator();

    Serial.print(F("Retransmissoes recebidas: "));
    Serial.println(retransmissions);

    Serial.print(F("Saltos: "));
    Serial.println(hops);

    showPath(index, hops, hashBytes);
    showRF(rssi, snr, cfo);

    separator();
  }

  // Desencriptar mensagens Public
  checkPublicMessage(
    len,
    rssi,
    snr,
    cfo,
    hops
  );
}

// Mostrar estado
void showStatus() {

  separator();

  Serial.print(F("Modo: "));

  switch (displayMode) {

    case MODE_ME:
      Serial.println(F("ME"));
      break;

    case MODE_ALL:
      Serial.println(F("ALL"));
      break;

    case MODE_DEBUG:
      Serial.println(F("DEBUG"));
      break;
  }

  Serial.println(F("RX ativo"));
  Serial.println(F("869.61875 MHz"));

  Serial.print(F("Mensagem carregada: "));
  Serial.print(txLength);
  Serial.println(F(" bytes"));

  Serial.print(F("Retransmissoes recebidas: "));
  Serial.println(retransmissions);

  separator();
}

// Mostrar comandos
void showHelp() {

  separator();

  Serial.println(F("COMANDOS DISPONIVEIS"));

  Serial.println(F("ME         : mensagens para mim"));
  Serial.println(F("ALL        : todas mensagens Public"));
  Serial.println(F("DEBUG      : todos pacotes RF e HEX"));
  Serial.println(F("LOAD <HEX> : carregar mensagem"));
  Serial.println(F("TX         : transmitir"));
  Serial.println(F("STATUS     : consultar estado"));
  Serial.println(F("HELP       : mostrar comandos"));

  separator();
}

// Inicializacao
void setup() {

  Serial.begin(115200);

  LoRa.setPins(8, 4, 7);

  if (!LoRa.begin(869618750L)) {

    while (1) {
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

  command.reserve(520);

  delay(2000);

  LoRa.receive();

  separator();

  Serial.println(F("MeshCore TX/RX iniciado"));
  Serial.println(F("869.61875 MHz"));
  Serial.println(F("Canal: Public"));
  Serial.println(F("Indicativo: CT1ESL"));
  Serial.println(F("Nome: Vitor"));
  Serial.println(F("Modo inicial: ME"));

  separator();

  showHelp();
}

// Ciclo principal
void loop() {

  while (Serial.available()) {

    char c = Serial.read();

    if (c == '\n') {

      command.trim();

      if (command.startsWith("LOAD ")) {

        command.remove(0, 5);
        loadPacket(command);

      } else if (command == "TX") {

        transmit();

      } else if (command == "ME") {

        displayMode = MODE_ME;
        Serial.println(F("Modo ME ativo"));

      } else if (command == "ALL") {

        displayMode = MODE_ALL;
        Serial.println(F("Modo ALL ativo"));

      } else if (command == "DEBUG") {

        displayMode = MODE_DEBUG;
        Serial.println(F("Modo DEBUG ativo"));

      } else if (command == "STATUS") {

        showStatus();

      } else if (command == "HELP") {

        showHelp();

      } else if (command.length() > 0) {

        Serial.println(F("Comando desconhecido"));
      }

      command = "";

    } else if (c != '\r') {

      if (command.length() < 520)
        command += c;
    }
  }

  int size = LoRa.parsePacket();

  if (size > 0) {
    receivePacket();
  }
}