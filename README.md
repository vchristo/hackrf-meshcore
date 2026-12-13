# HackRF MeshCore
Projeto experimental de integração entre HackRF One e MeshCore.

Objetivo inicial proposto: investigar a receção e descodificação dos sinais MeshCore/LoRa no computador, antes de qualquer ensaio de transmissão.

Equipamento conhecido de projetos anteriores: duas HackRF One e computador Linux. Confirmar versões de firmware, números de série e acessórios neste projeto.

Consultar ROADMAP.md, ESTADO_ATUAL.md e DECISOES.md.

O módulo independente destina-se a enviar e receber mensagens MeshCore por LoRa. A auditoria de reutilização e compatibilidade está no [relatório da Fase 1](logs/reports/fase-1-auditoria.md). O equipamento ligado tem LNA externo e está reservado à receção. O desenvolvimento TX será validado em simulação.
