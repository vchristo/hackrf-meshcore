# Decisões
- 2026-12-13 — Estrutura de projeto e documentação inicial.
- Proposta: começar por receção passiva e testes reproduzíveis.
- Não assumir que é possível utilizar MeshCore diretamente com HackRF sem implementar ou adaptar a camada física LoRa.
- Parâmetros de rádio permanecem por confirmar; não escolher valores arbitrários.

- Perfil inicial Portugal 433. Parâmetros PHY de referência e evidência no [relatório da Fase 1](logs/reports/fase-1-auditoria.md).
- RX e TX independentes, com seleção por série e coordenação exclusiva quando partilham um dispositivo.
- JSON inicial com `rx.enabled` verdadeiro e `tx.enabled` falso. Bloqueio de TX físico enquanto desativado. Montagem atual exclusiva para RX devido ao LNA externo e validação de TX exclusivamente em simulação.
- Reutilização do controlador local aprovada, mantendo o hf-radio-pc intacto. Python 3.11 isolado para o protocolo, com comunicação local com o componente SDR em Python 3.10.
