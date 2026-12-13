# Histórico
## 2026-12-13
- Criação da estrutura e documentos iniciais.
- Inventário preliminar do equipamento conhecido.
- Sem alterações de firmware, testes RF ou inicialização Git.
- Auditoria da Fase 1 registada em [logs/reports/fase-1-auditoria.md](logs/reports/fase-1-auditoria.md). Registados os requisitos de TX desativado por defeito, simulação e proteção da montagem RX com LNA externo.
- Fase 1 aprovada e registada no commit `cfe3c85`. Configuração, RX físico e TX simulado entregues na Fase 2. Resultados no [relatório da Fase 2](logs/reports/fase-2-tx-rx.md).
- Fase 2 aprovada. Segundo HackRF atribuído ao TX futuro, com transmissão física bloqueada.
- Fase 2 registada no commit `50fcc6b`. Fase 3 integrou a PHY LoRa e registou a escuta passiva em [logs/reports/fase-3-lora.md](logs/reports/fase-3-lora.md).
- Fase 3 aprovada e registada no commit `ff1015c`. Fase 4 integrou os caminhos atuais, texto de canais, anúncios assinados e o TX dedicado. Evidência em [logs/reports/fase-4-meshcore.md](logs/reports/fase-4-meshcore.md).
- Entrega de software da Fase 4 concluída. O launcher prepara dependências locais, corrige a importação de gr-lora_sdr e inicia RX por defeito. Validados RX real, TX em simulação e ativação explícita via JSON com teste do backend físico sem emissão.
