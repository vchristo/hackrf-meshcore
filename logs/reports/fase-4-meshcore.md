# Fase 4 — Protocolo MeshCore, terminal e TX dedicado

Data de referência 2026-12-13. Fase 3 aprovada e registada no commit local `ff1015c`.

## Alterações

- Integração local por pipes com o meshcore-pi fixado na Fase 2. O componente SDR permanece em Python 3.10 e o protocolo em Python 3.11.14. A criptografia de canais, o formato de mensagens e a verificação de assinaturas reutilizam as classes do upstream.
- O adaptador aceita caminhos com hashes de um, dois ou três bytes, preserva a ordem dos saltos e trata os códigos de transporte. Entrega uma vista sem caminho ao descodificador legado de canal ou anúncio, que só precisa do payload. Esta solução corrige a rejeição do comprimento codificado pela revisão fixada, sem alterar a biblioteca. [Formato MeshCore](https://github.com/meshcore-dev/MeshCore/blob/main/src/Packet.h#L492)
- Terminal com `receive`, `replay` e `send`, incluindo verificação ponta a ponta em memória com `send --simulate`. Suporta texto no canal Public e canais hashtag de nome conhecido, anúncios assinados e indicação de função de repetidor. A emissão implementada é de texto em canais de grupo, com o encaminhamento flood previsto no protocolo.
- O backend físico usa `hackrf_transfer` para um único burst, com ficheiro IQ temporário, número de amostras definido e sem repetição. Converte o IQ de 500 kS/s para a taxa configurada do HackRF com SciPy 1.8.0 do Ubuntu. A série permitida está fixada no backend em `000000000000000015a863dc2661bc87`. A série `0000000000000000d35c68dc2540491f` é exclusiva de RX. O JSON distribuído mantém `tx.enabled = false`. A operação de emissão exige um comando TX explícito. O operador verifica a montagem e as condições de emissão antes de o executar.

## Verificação anterior ao primeiro ensaio de emissão

O inventário USB das fases anteriores confirma as duas séries. A disposição física dos cabos, a carga, a atenuação, o nível admissível na entrada do LNA e o isolamento entre as portas não são observáveis por USB e permanecem por verificar na bancada. Nenhum ensaio de emissão foi realizado.

1. Identificar os cabos e as portas. Ligar apenas o TX dedicado a uma carga de 50 Ω adequada e usar atenuação e instrumentação apropriadas para a primeira medição conduzida. Verificar que a cadeia RX com LNA está protegida mesmo com o streaming parado.
2. Verificar a isolação TX→RX e confirmar, à potência que será usada, que o nível à entrada do LNA e do RX fica abaixo dos limites especificados pelos fabricantes, com margem. Verificar potência, largura ocupada, espúrias e conclusão do burst antes de usar antenas.
3. Confirmar no eQNAF as condições nacionais da montagem e do modo de utilização. A entrada europeia 44b para SRD não específicos cobre 433,05–434,79 MHz com 10 mW ERP e ciclo de funcionamento até 10%. A entrada 44a tem limite de 1 mW ERP. O ganho TX configurado no HackRF não é potência radiada. Confrontar as medições, perdas e ganho de antena com a entrada aplicável e controlar o tempo no ar antes de autorizar o ensaio. [ANACOM eQNAF](https://anacom.pt/render.jsp?contentId=1434178) · [Decisão harmonizada consolidada](https://eur-lex.europa.eu/eli/dec/2006/771(2)/2025-01-23/eng)

## Validação de software

Os testes verificam texto Public e hashtag, caminhos com hashes de dois e três bytes, códigos de transporte, assinatura de anúncio de repetidor e rejeição de assinatura alterada. O processo de transmissão foi substituído por um teste de chamada que confirma a série completa, o tamanho limitado e o bloqueio da série RX mesmo com TX ativo no JSON. O terminal concluiu a simulação de uma mensagem Public e rejeitou o envio físico com a configuração inicial.

Passaram 15 testes. O percurso mensagem → modulação → interpolação e quantização para IQ HackRF → recuperação de amostras → demodulação → descodificação voltou a produzir o texto original com CRC válido. A validação do TX físico terminou à fronteira da chamada ao utilitário, sem executar uma transmissão.

## Capturas e identificação

A repetição das seis tramas válidas da Fase 3 confirmou seis pacotes de texto de canal. A última trama, recebida às 13:31:20 UTC, passou a verificação de integridade do canal `Public` e devolveu o texto UTF-8. O caminho continha 21 hashes de dois bytes. As outras cinco tramas não corresponderam aos canais verificados. O texto captado e a saída do terminal ficam nos registos locais ignorados pelo Git.

A primeira escuta passiva da Fase 4, de 120 segundos, processou 959 971 328 bytes IQ, sem descartes pela fila. Foram extraídas quatro tramas com CRC válido e quatro com CRC inválido. O descodificador MeshCore recebeu só as tramas válidas na repetição do registo.

O ensaio integrado do comando `receive`, também de 120 segundos, processou 959 971 328 bytes IQ sem descartes pela fila. O terminal apresentou três tramas de canal com caminhos de um e dois bytes por hash. Nenhuma das três correspondeu ao canal `Public`. Não foram recebidos anúncios nas duas janelas da Fase 4. A classificação de um repetidor e a rejeição de anúncios adulterados foram validadas com um anúncio assinado em memória por uma identidade de teste efémera. Os hashes dos saltos recebidos não foram atribuídos a estações específicas.

## Entrega do launcher

`start.sh` determina os caminhos da extensão Python e da biblioteca nativa multiarch do gr-lora_sdr, exclui os pacotes Python da área do utilizador e valida o ambiente de protocolo. Se faltar uma dependência local, chama a preparação com revisões fixadas em `.local/` e repete a verificação. Sem argumentos inicia exclusivamente RX. `tx --simulate` não chama o dispositivo. O comando `tx` físico é explícito e usa a autorização dada por `tx.enabled` e a série autorizada, sem um segundo interruptor.

Validação final:

- O ciclo completo de simulação passou pelo launcher com `PYTHONPATH` inválido e sem `LD_LIBRARY_PATH` configurado pelo utilizador.
- A remoção temporária da biblioteca nativa local reproduziu a falha de importação. O launcher reinstalou a biblioteca com o cache local e concluiu novamente o ciclo de modulação, demodulação e apresentação do texto.
- `start.sh rx --seconds 6` recebeu uma trama de canal e processou 47 972 352 bytes IQ sem descarte.
- O comando de envio com o JSON de origem recusou TX. Os 15 testes passaram, incluindo a chamada simulada do utilitário de emissão com TX ativo no JSON e a rejeição da série RX nas mesmas condições.

A entrega de software da Fase 4 está concluída. A emissão e a entrega por RF ficam por ensaiar pelo operador. O perfil distribuído mantém TX desativado.
