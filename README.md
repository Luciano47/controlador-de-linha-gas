# 🛢️ Controlador de Linha de Gás — Simulador GLP

Simulador operacional de um terminal de gás GLP, em Python com interface gráfica (Tkinter, nativo do Python — sem dependências externas).

## Como rodar

```bash
python3 controlador_de_linha_gas.py
```

Precisa de um ambiente com tela (Windows, Linux com interface gráfica ou macOS), porque usa Tkinter.

## O que ele simula

- **4 tanques de armazenamento** (TQ-01 a TQ-04) com nível, volume, temperatura e pressão atualizados a cada segundo
- **Válvulas por tanque:** entrada, saída e segurança
- **Porto / central de controle:** modo AUTO (abre conforme o clima) ou MANUAL, com janela operacional por vento e visibilidade
- **Caminhões, navios e balsa** de carga/descarga:
  - *Carregando* = o GLP **sai** do tanque para o veículo/embarcação
  - *Descarregando* = o GLP **entra** no tanque
  - O fluxo só acontece com o porto aberto **e** a válvula certa do tanque aberta
- **Parada de emergência:** fecha tudo, abre as válvulas de segurança e bloqueia as operações até rearmar
- **Alarme de volume** ao atingir 92% da capacidade do tanque
- **Ambiente simulado:** temperatura, vento e visibilidade variando ao longo do tempo

## Correções nesta versão

- Alarme de tanque que já nasce acima de 92% não quebra mais o programa (atributo do alarme não era inicializado)
- Sentido do fluxo corrigido: carregar tira GLP do tanque, descarregar coloca
- O painel agora mostra o fluxo **real**: válvula fechada = fluxo zero, em vez de mostrar fluxo que não estava acontecendo
- Painel de fluxos renomeado para Entrada / Saída (antes dizia Líquido / Gás para os dois sentidos do mesmo GLP)
- Fechar a janela encerra a simulação corretamente
- Removidos imports não usados

## Estrutura

- `controlador_de_linha_gas.py` — programa completo (modelos `Tanque` e `Central` + interface `SimuladorGLP`)
