# Estado atual — 2026-12-13

Fases 1 a 3 aprovadas e registadas em `cfe3c85`, `50fcc6b` e `ff1015c`. Entrega de software da Fase 4 concluída e validada.

- HackRF terminado em `40491f`, firmware v2.0.1 e API 1.08, ligado ao LNA externo e reservado a RX.
- HackRF terminado em `61bc87`, firmware 2026.01.3 e API 1.10, dedicado a TX. A configuração inicial mantém `tx.enabled = false`. O primeiro ensaio de emissão depende da verificação física da montagem, do isolamento e das condições regulamentares.
- GNU Radio em Python 3.10 e meshcore-pi num subprocesso Python 3.11.14. A PHY passou a simulação em Portugal 433 e 868. A escuta passiva em Portugal 433 recuperou tramas LoRa e a repetição da captura confirmou uma mensagem MeshCore de `Public`.
- O launcher `start.sh` prepara o ambiente local, resolve a importação LoRa e inicia RX por defeito. O terminal suporta receção de mensagens e anúncios assinados e envio de texto de canal. A emissão física, a transferência via RF e a confirmação de entrega a um nó independente continuam por ensaiar.

Consultar os relatórios da [Fase 1](logs/reports/fase-1-auditoria.md), da [Fase 2](logs/reports/fase-2-tx-rx.md), da [Fase 3](logs/reports/fase-3-lora.md) e da [Fase 4](logs/reports/fase-4-meshcore.md).
