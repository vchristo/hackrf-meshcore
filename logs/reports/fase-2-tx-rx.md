# Fase 2 — Configuração e acesso HackRF

Data de referência 2026-12-13. A Fase 1 foi aprovada e registada no commit local `cfe3c85`. O utilizador autorizou a reutilização do código do hf-radio-pc. Os hashes dos quatro ficheiros de referência coincidem com os verificados na fase anterior.

## Implementação

- `config/meshcore.json` seleciona Portugal 433 e define números de série completos por direção. A identificação persiste por série e o índice USB não faz parte da configuração. O validador também aceita Portugal 868 com o conjunto correspondente de valores PHY.
- `hackrf_rx.py` adapta a estrutura ctypes e as chamadas RX de hf-radio-pc para abrir por série, aplicar ganhos e entregar blocos IQ de 8 bits com sinal. A fila limitada a oito blocos mantém a callback USB livre de espera. A instância conta blocos descartados quando a fila enche. Um bloqueio e o conjunto de séries abertas no processo coordenam a exclusividade e o ciclo global da libhackrf.
- `hackrf_tx.py` entrega amostras a um destino de simulação. O módulo rejeita TX físico independentemente dos valores do JSON. A configuração inicial mantém `rx.enabled = true` e `tx.enabled = false`. Na simulação com a mesma série, o coordenador suspende RX e tenta restaurá-lo após sucesso ou falha. Com séries distintas, a simulação mantém os ciclos RX e TX independentes.
- `meshcore_protocol.py` valida a comunicação local por pipes privados e JSON entre a aplicação em Python 3.10 e um subprocesso Python 3.11. O teste confirma os imports das classes de protocolo. O comando de diagnóstico não inicia um nó nem utiliza os transportes rádio do upstream. O transporte de mensagens e a integração com a PHY ficam para as fases LoRa e MeshCore.

## Ambiente e revisões

| Componente | Versão validada |
|---|---|
| GNU Radio do Ubuntu | 3.10.1.1 com Python 3.10.12 e NumPy 1.21.5 do sistema |
| gr-lora_sdr | `862746dd1cf635c9c8a4bfbaa2c3a0ec3a5306c9` |
| meshcore-pi | `85de8dc2f567ab02777869d46ad1c14528c85c7f` |
| Interpretador isolado do protocolo | Python 3.11.14 |

As seis dependências Python diretas e transitivas estão fixadas em `config/meshcore-requirements.txt`. O script de preparação instala as dependências em `.local/`, com código-fonte, venv e prefixo CMake dentro do projeto. Validada uma segunda execução com o cache local. Sem alterações às bibliotecas Python globais. As duas capturas CSV existentes são ignoradas pelo Git e continuam no disco.

## Validação

| Ensaio | Resultado |
|---|---|
| `/usr/bin/python3 -s -m unittest discover -s tests -v` | 7 testes passaram. Incluem ambos os perfis, validação de série e de booleanos, bloqueio de TX físico mesmo com o interruptor ativo, comutação com série partilhada, recuperação após erro TX e independência com séries diferentes. |
| RX físico com LNA externo e TX bloqueado | Abertura por série, configuração Portugal 433, leitura de um bloco de 262144 bytes IQ em memória e fecho do dispositivo. Nenhuma captura foi guardada. |
| Compilação local de gr-lora_sdr | Configuração, compilação e instalação locais concluídas. Imports de lora_sdr e gr-osmosdr no mesmo Python 3.10 validados. Instanciados `modulate` e `frame_sync` para SF9/preâmbulo 16 e SF7/preâmbulo 32. O CTest não encontrou testes upstream. |
| Processo isolado de protocolo | Python 3.11.14 respondeu via pipe à consulta iniciada em Python 3.10 e carregou `BasicMesh`, `CompanionRadio`, `Dispatch`, `Interface` e `MC_Packet`. |

A primeira tentativa de importar o módulo LoRa instalado precisou de correção do caminho de bibliotecas para o subdiretório multiarch `lib/x86_64-linux-gnu`. A importação e a instanciação passaram com esse caminho. Uma sondagem inicial de imports do protocolo incluiu o script executável `readonlydevice`, que inicia um loop com a interface mock ao ser importado. A execução foi interrompida e o diagnóstico final importa apenas as classes reutilizáveis.

## Limites para a próxima fase

Validada a aquisição IQ, com demodulação, enquadramento, vetores de payload binário e receção de tramas de repetidores ainda por ensaiar. A validação com dois equipamentos físicos está pendente. A montagem atual continua exclusivamente RX. O utilizador aprovou a Fase 2 e confirmou a ligação de um segundo HackRF, reservado para TX futuro. O JSON atribui a série `000000000000000015a863dc2661bc87` a TX e mantém o bloqueio físico.
