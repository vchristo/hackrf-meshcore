# MeshCore — LoRa32u4 II V1.3

## Hardware

- BSFrance LoRa32u4 II V1.3
- ATmega32u4
- Identificador experimental do repetidor: E51C73
- Placa Arduino: adafruit:avr:feather32u4
- Bibliotecas: LoRa 0.8.0 e Crypto 0.4.0

## Configuração RF

| Parâmetro | Valor |
|---|---|
| Frequência | 869.61875 MHz |
| Bandwidth | 62.5 kHz |
| Spreading Factor | 7 |
| Coding Rate | 4/6 |
| Preamble | 32 |
| Sync Word | 0x12 |
| Potência TX | 10 dBm |
| CRC | Ativo |

## Funcionalidades do repetidor

- Retransmissão FLOOD.
- Limite de 32 saltos.
- Fila de dois pacotes.
- Expiração da fila após 10 segundos.
- Atraso aleatório de retransmissão.
- Prevenção de loops.
- Cache de 32 mensagens durante 120 segundos.
- Intervalo entre emissões proporcional ao airtime.
- Diagnóstico através da porta série.
- Monitorização da tensão da bateria.
- Consulta remota de estado.

## Monitorização da bateria

Leitura através de A9, com PB0 em nível HIGH.

Conversão calibrada experimentalmente:

    voltage = ADC * 4.30 / 1024

Validação com USB ligado:

- Multímetro: 3.93 V.
- Firmware: 3.95 V.

Falta validar exclusivamente com alimentação por bateria.

## Consulta remota

Implementação experimental baseada no formato
GET_STATUS e PATH RESPONSE do MeshCore/LusoFW.

- AES-128 ECB.
- HMAC-SHA256 truncado a dois bytes.
- Chave partilhada de 32 bytes.
- Timestamp para proteção contra repetição durante
  o funcionamento do repetidor.
- Identificador experimental do cliente: C1.
- Identificador do repetidor: E51C73.
- Consulta por iniciativa do utilizador.

Não implementa login nativo MeshCore, Ed25519
ou negociação de chaves.

A proteção contra repetição não persiste após reinício.
O MAC de dois bytes oferece proteção limitada.

## Gerar a chave privada

Executar apenas numa instalação nova, sem substituir
uma chave existente:

    python3 - <<'PY'
    import secrets
    import os
    os.umask(0o077)
    from pathlib import Path
    p = Path("firmware/lora_rpt/status_key.h")
    key = secrets.token_bytes(32)
    with p.open("x", opener=None) as f:
        f.write("#pragma once\n")
        f.write("static const uint8_t statusKey[32] = {")
        f.write(", ".join(f"0x{x:02X}" for x in key))
        f.write("};\n")
    p.chmod(0o600)
    PY

O ficheiro status_key.h nunca deve ser publicado.
O cliente Python e o repetidor utilizam a mesma chave.

## Compilação

    arduino-cli compile --fqbn adafruit:avr:feather32u4 firmware/lora_rpt

    arduino-cli compile --fqbn adafruit:avr:feather32u4 firmware/lora_node

## Instalação do repetidor

Confirmar previamente a porta série correta.

    arduino-cli upload --fqbn adafruit:avr:feather32u4 --port /dev/ttyACM1 firmware/lora_rpt

## Cliente gráfico

Dependências adicionais: pyserial, cryptography e Tkinter,
além das dependências existentes do projeto.

    python3 meshcore_serial.py --port /dev/ttyACM0

O botão Estado do repetidor permite consultar:

- Tensão da bateria.
- Tempo de funcionamento.
- Pacotes recebidos e transmitidos.
- Duplicados.
- Ocupação da fila.
- Tempo de emissão.
- RSSI e SNR do pedido.
- Saltos do pedido e da resposta.

## Validação em 19/12/2026

- Retransmissão FLOOD: validada.
- Prevenção de loops e duplicados: validada.
- AES e HMAC: testados.
- Pedido remoto: validado.
- Descodificação da resposta: validada.
- Interface gráfica: validada.
- Circulação da resposta por outros repetidores: observada.

## Limitações e trabalho futuro

- Validar funcionamento exclusivamente por bateria.
- Completar os contadores de diagnóstico remoto.
- Corrigir os contadores RX FLOOD/DIRECT.
- Melhorar a apresentação do tempo de funcionamento.
- Adicionar indicador gráfico da bateria.
- Validar estabilidade prolongada e utilização da stack.
- Validar instalação a partir de um clone limpo.
- Verificar conformidade regulamentar da emissão.
- Compatibilidade com clientes MeshCore oficiais não validada.
