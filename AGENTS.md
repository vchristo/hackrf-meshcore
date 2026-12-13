# Regras do projeto
- Trabalhar por fases; validar cada etapa antes de avançar.
- Não alterar firmware ou hardware sem autorização.
- Não transmitir em frequências sem autorização; testes iniciais em receção ou carga fictícia adequada.
- Não introduzir dependências pagas sem aprovação; distinguir gratuito de sem custo adicional.
- Registar alterações, testes e limitações em logs/reports/.
- Não guardar chaves privadas ou credenciais no Git.
- Na montagem atual com LNA externo, usar o HackRF exclusivamente para RX e testar TX apenas em simulação. O JSON inicial deve ativar RX e desativar TX. TX desativado deve bloquear o acesso físico, e qualquer ativação requer autorização expressa.
