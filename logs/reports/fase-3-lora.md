# Fase 3 — PHY LoRa e receção passiva

Data de referência 2026-12-13. A Fase 2 foi aprovada e registada no commit local `50fcc6b`. O JSON associa o RX com LNA à série `0000000000000000d35c68dc2540491f` e reserva a série `000000000000000015a863dc2661bc87` para TX futuro. `hackrf_info` confirmou os firmwares v2.0.1 e 2026.01.3 e as APIs 1.08 e 1.10, respetivamente. A cadeia de escuta abriu apenas a série RX para streaming. TX físico permaneceu bloqueado.

## Implementação

- `src/lora_tx.py` compõe os blocos físicos do gr-lora_sdr fixado na Fase 2. Usa a entrada hexadecimal do bloco de whitening para preservar todos os valores de byte, aplica o preâmbulo do perfil e devolve IQ complexa em memória.
- `src/lora_rx.py` usa o sincronizador com preâmbulo explícito por perfil, os blocos de demodulação, descodificação de cabeçalho, dewhitening e verificação CRC. Recolhe bytes e a indicação de CRC nas tags de saída.
- `src/lora_listen.py` converte o fluxo IQ de 8 bits para amostras complexas e canaliza o sinal de 4 MS/s para 500 kS/s. Para afastar o canal da componente DC, o HackRF recebe com o oscilador a 433,125 MHz e o filtro traduz digitalmente o canal centrado em 433,375 MHz.
- A PHY usa o mesmo commit público `862746dd1cf635c9c8a4bfbaa2c3a0ec3a5306c9`. O ensaio operou em Portugal 433, BW 62,5 kHz, SF9, CR 4:6, sync word privado `0x12`, preâmbulo de 16 símbolos, cabeçalho explícito e CRC ativo.

## Simulação

Nove testes passaram. Os testes PHY recuperaram um payload binário de 255 bytes, incluindo `00` e `ff`, com desvio de 600 Hz e ruído aditivo nos dois perfis. Um teste isolado apresentou ao verificador um CRC incorreto e confirmou a saída com o payload intacto marcado como inválido. Os sete testes de configuração e controlo de rádio também passaram. A alteração da série TX de referência tornou necessário indicar explicitamente a série RX nos dois testes que simulam um único dispositivo.

Durante a integração, o GNU Radio 3.10.1.1 sofreu uma falha nativa com o coletor Python sem uma referência viva e o primeiro teste binário expôs a ordem dos parâmetros do whitening. A retenção da referência até ao fim do fluxo e a configuração da entrada hexadecimal corrigiram os dois casos. A validação final correu com o GNU Radio e o Python 3.10 existentes.

## Escuta RF

O registo lista os bytes descodificados pela PHY antes da interpretação da mensagem MeshCore. O RSSI calibrado em dBm não está disponível nesta montagem. O sincronizador dispõe de uma saída diagnóstica separada de SNR que a revisão fixada não associa às tags das tramas verificadas. A saída por trama apresenta ambas as métricas como `null`.

Janela de 180 segundos. Foram processados 1,439,956,992 bytes de IQ em memória, com 0 blocos descartados pela fila. Foram extraídas **6 tramas**, 6 com CRC válido, 0 inválido e 0 sem CRC. O total conta tramas entregues pelo descodificador e pode excluir sinais cujo cabeçalho não foi recuperado. Nenhuma captura IQ foi guardada. A saída original da escuta ficou em `.local/fase-3-rx.jsonl`, ignorada pelo Git.

### Tramas recebidas

| UTC | Bytes | CRC | RSSI | SNR | Payload LoRa hexadecimal |
|---|---:|---|---|---|---|
| 13:28:31.838 | 55 | válido | — | — | `154911db5721e2cfe2b00a54f827e0650a5476998dc3c0c068bc10cc8556befaa31084ea23268bc3a6fc5ab5e6fbbb13147ecd64b4e700` |
| 13:28:43.537 | 59 | válido | — | — | `154b11db5721e2cfe2b00a54f827e0650a54dfc1babe865a8dc3c0c068bc10cc8556befaa31084ea23268bc3a6fc5ab5e6fbbb13147ecd64b4e700` |
| 13:28:44.519 | 63 | válido | — | — | `154d11db57213c3577c43f133384a95def0e260a338411b07c37865a8dc3c0c068bc10cc8556befaa31084ea23268bc3a6fc5ab5e6fbbb13147ecd64b4e770` |
| 13:29:04.344 | 147 | válido | — | — | `15474edd4a371d7393747d057699865a8ddf06f62722173b6f7d23ec4b9983b294a8a7b1926406cfc2720a9cd4fbf0fa131d20b202093c83cc7d292ac18aa5cfc0bbaee28256d4a0ffdeb8fc490ac4b4ec18e03da258d52c260506c578008ee353e7b6d7d1bdb18a17b87a7db12270087d0a9e8e6f16a9d6e51937051ab71ad8ae5ee135ef6031a4bf90f978778f844b566967` |
| 13:31:05.855 | 108 | válido | — | — | `1507a9cfe1deba4d868134f56c5cda68e10ed112e1bd39577b344a7241e78dd1ba922a53171819ad073c295d211bf43ba5e19167c22eb860af87fb7f39a0c8ba22ba7401ae6bd2dc04d8105011168036a7ed288a194328e710f7ad484b6cd1298518c21753a2282f7a6868c5` |
| 13:31:20.306 | 127 | válido | — | — | `1555b04ad570dada555559ebca666ca90ba624081bc09bf3e2cfbb5877c43c35968d72badeadba974d0a865a11924202010529ac22cbc6dc5e607cc097fed89b5383c8c0531701d6e07da23c1ad2118e9f679eba0a60504e7325f5ab95a2167b453471600e85a4f4faa8acef2cb6f0e9feaf16567fd1c38ab53c308ebe2870` |

As tramas das 13:28:31 e 13:28:43 têm cabeçalho `0x15`, compatível com uma mensagem de grupo em modo flood MeshCore. O comprimento de caminho codifica 9 e 11 saltos de dois bytes, respetivamente. Após o caminho, os 35 bytes de conteúdo são idênticos. Os caminhos distintos para o mesmo conteúdo são evidência de retransmissão pela malha. A identidade do último emissor permanece por confirmar. [Formato de pacote do firmware MeshCore](https://github.com/meshcore-dev/MeshCore/blob/main/src/Packet.h#L492) · [Serialização](https://github.com/meshcore-dev/MeshCore/blob/main/src/Packet.cpp#L426)

A leitura dos caminhos é uma verificação manual da captura. O `meshcore-pi` fixado na Fase 2 espera comprimentos de caminho até 63 no seu parser de entrada. O octeto de caminho observado, por exemplo `0x49`, inclui também o tamanho do hash dos saltos. A compatibilidade com este formato precisa de validação na Fase 4, antes de integrar a descodificação de mensagens. [Parser do meshcore-pi](https://github.com/brianwiddas/meshcore-pi/blob/85de8dc2f567ab02777869d46ad1c14528c85c7f/packet.py#L273)

A Fase 3 foi aprovada. O utilizador destinou o segundo HackRF a TX físico futuro, sujeito às verificações prévias à emissão.
