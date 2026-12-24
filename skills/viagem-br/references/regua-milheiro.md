# Régua do milheiro

Como a skill compara uma emissão em milhas com o preço em dinheiro e chega ao veredito. O cálculo roda em `scripts/milheiro.py`, que lê dois lugares: as médias de referência, nas tabelas do fim deste arquivo, e os valores da pessoa, em `~/.viagem-br/regua-milheiro.md`. O valor da pessoa vence a média, programa por programa.

## Fórmula

milheiro da emissão = (preço cash − taxas de emissão) ÷ milhas × 1.000

- Preço cash: o da mesma rota, mesma cabine, mesmas datas. No Brasil ele já vem com a taxa de embarque embutida; por isso a taxa sai do lado do dinheiro.
- Taxas de emissão: as cobradas em dinheiro pelo programa que emite. Taxa zerada vinda do seats-aero é placeholder do cache: valor real só no checkout. Nunca tratar 0 como fato: nesse caso, `--taxas desconhecida` no script, e o resultado sai marcado.
- Mesma base de passageiros: preço, taxas e milhas do grupo inteiro, ou os três por pessoa (armadilha 31).
- Taxa igual ou maior que o preço em dinheiro: o milheiro dá zero ou negativo e o veredito é pagar em dinheiro.

## Régua de veredito

Compare o milheiro da emissão com o valor da sua régua para o programa que emite. Com os pontos ainda no banco (Livelo, Esfera), quem decide é outra conta: seção Pontos do banco.

- **Milheiro da emissão ACIMA do valor da régua:** as milhas valem mais nesta emissão do que custam para repor. Favorável a emitir com milhas que você já tem; comprar pontos para emitir também é razoável. Exemplo com números inventados: milheiro de R$ 50 contra régua de R$ 30. Neste caso, 100 mil milhas compradas por R$ 3.000, mais as taxas, cobrem um bilhete que custaria R$ 5.000 além das taxas.
- **Milheiro da emissão IGUAL ou ABAIXO do valor da régua:** comprar pontos para esta emissão custa mais do que entrega. O padrão é pagar em dinheiro e preservar as milhas. Não recomendar compra de pontos; emitir milhas existentes é exceção, só com critério declarado (ex.: preservar caixa), nunca como "economia".
- **Programa sem valor em lugar nenhum:** o script calcula o milheiro e marca `[FALTA: valor da sua régua]`. A decisão de comprar pontos fica pendente até a pessoa dizer o valor.
- **Programa que a pessoa não gravou:** vale a média de referência, e o resultado sai marcado `[MÉDIA DE REFERÊNCIA]`. Diga isso ao usar, sem apresentar como o custo real da pessoa.
- **Veredito SEMPRE em termos de milheiro** (ex.: "milheiro de R$ 38 contra régua de R$ 30"), nunca como "economia de X%": percentual esconde o custo de repor as milhas.
- **Bagagem desigual invalida a comparação:** preço listado é SEM bagagem; se a emissão inclui bagagem e o preço em dinheiro não, ajuste antes de dar o veredito (os dois lados com as mesmas regras de bagagem).

## Ida e volta: o dinheiro que a emissão evita

Numa viagem de ida e volta, emitir um sentido obriga a comprar o outro em dinheiro, e em só-ida. Quando o bilhete de ida e volta sai mais barato que a soma dos dois só-ida, comparar a emissão com o só-ida do seu sentido conta um dinheiro que a pessoa não ia gastar. O lado do dinheiro da fórmula é o que a emissão evita:

- **Os dois sentidos em milhas:** a compra em dinheiro mais barata da viagem (o menor entre o bilhete único e a soma dos dois só-ida), contra a soma das milhas e das taxas dos dois sentidos.
- **Um sentido só em milhas:** essa compra menos o só-ida do outro sentido, que continua sendo comprado.

Com dois só-ida mais baratos que o bilhete único, o resultado é o próprio só-ida do sentido. O script faz a conta com os três preços: `python3 scripts/milheiro.py --ida-e-volta <ida e volta> --so-ida <só-ida da ida> --so-volta <só-ida da volta> --sentido <ida, volta ou os-dois> --taxas <taxas> --milhas <milhas> --programa <programa>`.

Ordem das contas: cada sentido sozinho. Sentido que passa da régua vai em milhas, e o outro se decide contra o próprio só-ida (`--cash`), porque o desconto do bilhete único já se perdeu. Nenhum passou sozinho: os dois juntos (`--sentido os-dois`, milhas e taxas somadas). Nada passou: dinheiro.

## Ponto de equilíbrio

Quando a emissão vem sem número (o seats.aero escondeu o preço, não acompanha a rota ou não cobre o programa), a conta vira ao contrário:

pontos de equilíbrio = (preço cash − taxas de emissão) ÷ valor da régua × 1.000

Abaixo desse número de pontos, a emissão passa da régua; nele ou acima, o padrão é pagar em dinheiro. É o que a pessoa compara com o que o site do programa pedir. Comando: `python3 scripts/milheiro.py --equilibrio --cash <preço> --taxas <taxas> --programa <programa>`. Com `--taxas desconhecida` o limite sai calculado com taxa zero, e o real é menor. Preço e taxas entram no total do grupo; com `--pax <número de passageiros>` o limite sai por pessoa e no total, pra comparar na mesma base que o site do programa mostrar. Em ida e volta, os três preços entram no lugar de `--cash` e o script devolve os três limites de uma vez (só a ida, só a volta, os dois juntos): `python3 scripts/milheiro.py --equilibrio --ida-e-volta <ida e volta> --so-ida <só-ida da ida> --so-volta <só-ida da volta> --taxas desconhecida --programa <programa> --pax <número de passageiros>`.

## Pontos do banco: quantos transferir e se valem

Quem tem os pontos na Livelo ou na Esfera não paga a emissão em milhas do programa, paga em pontos do banco, e a proporção muda a conta: 1.000 Avios da Qatar custam 3.000 pontos Livelo. A régua do programa não sabe disso, então a emissão pode passar da régua de Avios e ainda assim ser troca ruim pra quem vai transferir.

pontos a transferir = milhas da emissão × pontos por milha ÷ (1 + bônus), arredondado pra cima, ou o mínimo de transferência do banco, se for maior
rende por 1.000 pontos do banco = (dinheiro que a emissão evita − taxas) ÷ pontos a transferir × 1.000

Comando: `python3 scripts/milheiro.py --banco <banco> --proporcao <pontos por milha> --milhas <milhas do grupo> --programa <programa> --saldo <pontos no banco> --cash <preço> --taxas <taxas>`. A comparação é contra o que custa repor 1.000 pontos do banco: a régua que a pessoa gravou pro banco (`--gravar regua Livelo <valor>`); sem ela, o preço de referência da tabela do fim. Acima desse valor, transferir compensa; igual ou abaixo, o padrão é pagar em dinheiro e guardar os pontos.

Os exemplos usam números inventados e as médias de referência (Livelo R$ 30, Esfera R$ 35, Smiles R$ 16).

- **Proporção alta:** 45.000 Avios a 3 por 1 são 135.000 pontos; contra R$ 2.700 em dinheiro, cada 1.000 pontos rendem R$ 20, abaixo de R$ 30: dinheiro.
- **O mínimo pesa em voo barato:** 6.000 milhas da Smiles a partir da Esfera, que só transfere de 30.000 pontos pra cima, gastam os 30.000, e as 24.000 que sobram só valem pra quem já tem uso pra elas. O script lê o mínimo da tabela de `references/fatos-programas.md`, seção Antes de transferir, e `--minimo <pontos>` troca pelo do app.
- **Ida e volta:** decidir um sentido por vez erra em três casos: com o mínimo de transferência, que no mesmo programa conta uma vez só; com saldo que só cobre um sentido; e com o só-ida quase no preço do ida e volta, comum em voo pra fora do Brasil. Com os três preços da viagem, `--milhas-ida`, `--taxas-ida`, `--milhas-volta` e `--taxas-volta`, o script soma o custo dos quatro jeitos (dinheiro, taxas e pontos pelo preço de referência) e fica com o mais barato que cabe no saldo. Volta por outro programa: `--programa-volta` e `--proporcao-volta`, e cada transferência paga o seu mínimo.
  - Esfera pra Smiles, 40.000 milhas na ida e 6.000 na volta, R$ 2.500 a viagem e R$ 700 a volta sozinha: 46.000 pontos numa transferência só, e a volta custa 6.000 deles. Rodada à parte, ela pagaria 30.000 e pareceria ruim.
  - Livelo, ida a 27.000 Avios da Qatar (R$ 400 de taxas) e volta a 40.000 milhas da Smiles (R$ 500), R$ 6.000 a viagem, R$ 5.000 e R$ 4.500 os só-ida: sozinhas, a ida rende R$ 13,58 por 1.000 pontos e a volta, R$ 12,50. Juntas, são 121.000 pontos e R$ 1.470 a menos que em dinheiro.
- **Taxa desconhecida:** com `--taxas desconhecida`, o script diz até que taxa a troca ainda compensa.
- **Bônus:** o que a pessoa viu no app entra com `--bonus <percentual>`. Mostrar os dois números, sem e com bônus.
- **Parte das milhas já no programa:** as que a pessoa tem também valem dinheiro. Tirar do lado do dinheiro o valor delas (`--estimar`) e fazer a conta só do que falta transferir. Ex.: 60.000 milhas da Smiles contra R$ 1.500, com 50.000 já na conta: elas valem R$ 800, ficam R$ 700, e os 10.000 pontos Livelo que faltam rendem R$ 70 por 1.000. Contando as 60.000 como se viessem do banco, sairia R$ 25, abaixo dos R$ 30, e o veredito viria errado. Em ida e volta com um sentido só em milhas, o dinheiro que a emissão evita é a viagem menos o só-ida do outro sentido, e esse só-ida volta na hora de comparar. Ex.: ida de 20.000 milhas com R$ 60 de taxas, 5.000 delas já na conta, viagem a R$ 2.000 e volta sozinha a R$ 1.400. O Total do script dá R$ 510; com os R$ 80 das milhas e a volta, a viagem sai R$ 1.990.
- **Comparar emissões:** todas na mesma moeda, que é o ponto do banco, e fica a de menor Total, o valor que o script dá somando os pontos, pelo que custam, e as taxas. Só os pontos enganam: 27.000 com R$ 600 de taxas saem R$ 1.410, e 30.000 com R$ 60 saem R$ 960.
- **Loja do próprio banco** (o programa `livelo` no seats.aero): paga em pontos dele, sem transferência. O banco vai também em `--programa`, e `--proporcao` fica de fora.
- **Emissão sem preço em milhas:** `--equilibrio` com `--banco`, `--proporcao` e `--saldo` diz até quantas milhas compensa. O limite deixa de sair da régua do programa e sai do que 1.000 milhas custam em pontos do banco: a 3 por 1 e R$ 30 por 1.000 pontos, são R$ 90 por 1.000 milhas. Junto vem até onde o saldo chega, e vale o menor dos dois.

## Regra da moeda (programas não somam)

Pontos de programas diferentes **não somam nem se comparam**. Cada programa é uma moeda com custo e poder de emissão próprios: comparar o milheiro de um programa com o de outro não diz nada, porque as moedas e as entregas são diferentes. Comparação entre programas só existe numa forma: **o custo total em dinheiro da mesma viagem** (milhas × valor da régua + taxas, mesma rota/cabine/datas). Saldos de programas distintos listam-se separados; total, se precisar, em reais. Com os pontos ainda no banco a moeda é uma só, o ponto dele, e as opções se comparam pelo Total da seção anterior.

## Regra de leitura

Sempre separe a companhia que voa do programa que emite (ex.: voa Emirates, emite Smiles). O milheiro é do programa que emite; a experiência de voo é da companhia que opera. Fatos por programa que não podem errar: `references/fatos-programas.md`.

## Como achar o seu número

O valor da régua é o máximo que você aceita pagar por 1.000 milhas daquele programa. Quem compra milhas ou assina clube olha o que pagou da última vez: valor pago ÷ milhas recebidas × 1.000. As médias de referência servem pra começar; troque pelos seus valores, porque o preço muda com a promoção, com o clube e com o seu perfil.

## Onde ficam os seus valores

Em `~/.viagem-br/regua-milheiro.md`, fora da pasta da skill, pra atualização não apagar. Grava-se por comando:

- `python3 scripts/milheiro.py --gravar regua <programa> <valor>`: o máximo que a pessoa aceita pagar por 1.000 milhas.
- `python3 scripts/milheiro.py --gravar preco <programa> <valor>`: o que ela costuma pagar.

O comando cria o arquivo, troca só a linha daquele programa e, na régua, renova a data. Aceita `20`, `20,50` ou `"R$ 20,50"`. Programa que ela não gravou segue na média. Programa fora das tabelas entra com o nome que o seats.aero usa (ex.: `united`, `turkish`). Pra voltar à média, apague a linha do programa naquele arquivo. Quem preferir pode editar o arquivo num editor de texto, no mesmo formato.

## Médias de referência: régua

R$ por 1.000 milhas, valor máximo por programa. Médias de novembro de 2026. SUMA são 10 euros, a R$ 6,1317 o euro (06/11/2026).

Não edite esta tabela: a atualização da skill substitui este arquivo. O `(média)` ao lado de cada valor é o que faz o resultado sair marcado `[MÉDIA DE REFERÊNCIA]`.

<!-- regua:inicio -->
| Programa | Valor máximo (R$ por 1.000) |
|---|---|
| Azul | 14 (média) |
| Smiles | 16 (média) |
| LATAM Pass | 25 (média) |
| Avios | 56 (média) |
| Miles & Go | 35 (média) |
| Lifemiles | |
| SUMA | 61,32 (média) |
| Aeroplan | 70 (média) |
| Flying Blue | 75 (média) |
| Aegean | 68 (média) |
| JAL | 84 (média) |
| Connectmiles | |
<!-- regua:fim -->

Última atualização da régua (DD/MM/AAAA): 08/11/2026

Essa é a data das médias. Passados 90 dias dela, o resultado que usa média sai com `[RECONFIRMAR]` e pede pra ver se há versão nova da skill. O valor da pessoa segue a data do arquivo dela, com a mesma regra dos 90 dias: preço de milha muda rápido. O script entende `iberia`, `british`, `qatar` e `finnair` como Avios, `flyingblue` como Flying Blue, `copa` como Connectmiles e `tap` como Miles & Go.

## Médias de referência: preço

R$ por 1.000 milhas: o que se costuma pagar em cada programa. Serve só pra dizer "em milhas fica mais ou menos isso". O veredito continua na régua acima. Programa cobrado em outra moeda: converta pra reais antes de gravar.

<!-- preco:inicio -->
| Programa | Preço de referência (R$ por 1.000) |
|---|---|
| LATAM Pass | 25 (média) |
| Smiles | 16 (média) |
| Azul | 14 (média) |
| Avios | 56 (média) |
| Miles & Go | 35 (média) |
| Aegean | 68 (média) |
| Livelo | 30 (média) |
| Esfera | 35 (média) |
| Flying Blue | 75 (média) |
| Aeroplan | 70 (média) |
| JAL | 84 (média) |
| AAdvantage | 100 (média) |
| Skywards | 100 (média) |
| SUMA | 61,32 (média) |
<!-- preco:fim -->

Comando: `python3 scripts/milheiro.py --estimar --milhas N --taxas T --programa P`. Programa sem valor sai `[FALTA: seu preço de referência]`.
