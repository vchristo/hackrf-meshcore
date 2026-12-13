# Estado atual — 2026-12-13

Fase 1 aprovada e registada no commit `cfe3c85`. Fase 2 aprovada e registada no commit `50fcc6b`. Fase 3 aprovada.

- HackRF RX com LNA externo. Série `0000000000000000d35c68dc2540491f`, Board ID 4, firmware v2.0.1 e API 1.08.
- HackRF reservado a TX futuro. Série `000000000000000015a863dc2661bc87`, firmware 2026.01.3 e API 1.10. TX físico continua bloqueado.
- A abertura por série e a aquisição IQ física foram validadas no perfil inicial Portugal 433. TX físico bloqueado. Comutação com uma série e operação independente com duas séries validadas em simulação.
- GNU Radio 3.10.1.1 preservado. O gr-lora_sdr foi compilado e importado localmente com o Python 3.10 e NumPy 1.21.5 do sistema. O meshcore-pi foi importado num subprocesso Python 3.11.14 isolado e testado por comunicação local.
- A PHY LoRa passou a simulação nos dois perfis. Em Portugal 433, a escuta passiva recebeu seis tramas com CRC válido e observou retransmissões compatíveis com MeshCore. A interpretação de mensagens aguarda a Fase 4.

Consultar os relatórios da [Fase 1](logs/reports/fase-1-auditoria.md), da [Fase 2](logs/reports/fase-2-tx-rx.md) e da [Fase 3](logs/reports/fase-3-lora.md).
