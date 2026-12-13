# Estado atual — 2026-12-13

Fase 1 aprovada em 2026-12-13.

- Um HackRF One ligado com LNA externo, reservado a RX. Série `0000000000000000d35c68dc2540491f`, Board ID 4, firmware v2.0.1 e API 1.08, conforme inventário do utilizador.
- Perfil inicial Portugal 433. O relatório documenta também Portugal 868 e os parâmetros PHY verificados no código de referência.
- GNU Radio 3.10.1.1 e gr-osmosdr importam com o Python 3.10 do sistema e NumPy 1.21.5. O gr-lora_sdr continua por compilar e o meshcore-pi requer Python 3.11 ou superior.
- A comunicação USB e a aquisição RF tinham sido verificadas pelo utilizador. A repetição de `hackrf_info` fora do sandbox confirmou a identificação USB. A auditoria decorreu sem ensaios RF.
- Sem nó MeshCore físico de referência. Suporte a dois HackRF continua no âmbito.

Consultar o [relatório da Fase 1](logs/reports/fase-1-auditoria.md).
