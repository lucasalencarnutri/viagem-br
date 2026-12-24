# seats.aero: como o servidor funciona

O servidor é o MCP oficial, `https://seats.aero/mcp`, e cada pessoa usa a própria conta. Medido em 2026-11-01; login, recorte por banco e `max_fees` revistos em 2026-11-07; limites de conta conferidos em 2026-11-08; rota doméstica, filtro de preço e rotas monitoradas, em 2026-11-09; lista de programas, LATAM Pass, Finnair, paginação, proporção por banco, `min_seats` e preço de clube, em 2026-12-24. Mudou o servidor: re-testar e atualizar com data.

| Item | Como funciona |
|---|---|
| Sem login | De graça e sem cadastro: só voos dos próximos 60 dias, sem busca ao vivo e sem alerta, limite de 1.000 requisições por IP por dia. Data fora dos 60 dias dá erro (armadilha 24) |
| Filtro de preço | Por padrão o seats.aero esconde emissão de preço dinâmico muito alto, e a resposta vem `filtered` (armadilha 41). Sem login não dá pra desligar |
| Rotas monitoradas | `list_routes` com dois destes três: `origin`, `destination`, `mileage_program`. Com origem e destino, devolve os programas que o seats.aero acompanha na rota, e funciona sem login. Em 2026-11-09: CGH→SDU, 11 programas; VCP→MCO, 3 (`aeroplan`, `azul`, `united`); GRU→MAD, 15. Emirates, Iberia e British não acompanhavam rota doméstica. Nas 5 rotas testadas a lista veio igual nos dois sentidos. Com `origin` e `mileage_program`, devolve as rotas de um programa: em 2026-12-24, `latam` tinha 19 saindo de GRU e nenhuma de SDU, VCP ou POA; `finnair`, 6 de GRU, nenhuma doméstica |
| Com login | Só com assinatura Pro do seats.aero: calendário inteiro, busca ao vivo, alertas e mais ferramentas. Login: `claude mcp login seats-aero`, ou `claude mcp login plugin:viagem-br:seats-aero` quando o servidor vem do plugin (a pessoa faz, no Terminal e no navegador dela) |
| Busca | `get_flights` com `origins` e `destinations` em lista, `cabin` com um valor só (uma chamada por cabine), `start_date` e `end_date` (até 60 dias por chamada), `max_results` (padrão 25, teto 50), `offset`, `sort`, `programs`, `operating_carriers` (companhia que voa, ex.: `G3`, `AD`), `max_stops` (padrão 0 = só direto, armadilha 15), `min_seats` (passe o PAX: em 2026-12-24, sem login, GRU→AEP pela Smiles trazia um voo com 1 assento só, que saiu da lista com 2; a Azul, sem contagem, continua aparecendo), `max_fees` em centavos de dólar (armadilha 26). A resposta traz `status` (`results`, `filtered` ou `no_availability`), `truncated_by` (quantos resultados ficaram fora do corte), `total`, `has_more`, `next_offset` (o valor de `offset` que traz a página seguinte) e `search_url` (a mesma busca no site) |
| Frescor | `minutes_old` (7 dias ≈ 10 mil minutos) |
| Programas | 35 em `programs` (2026-12-24), com `smiles`, `azul`, `latam`, `iberia`, `british`, `qatar`, `finnair`, `lifemiles`, `livelo`, `jal`, `asiamiles` e `jetblue`. TAP Miles&Go e SUMA fora. `latam` é a LATAM Pass, com cobertura parcial (armadilhas 44 e 45); voo da LATAM aparece também por `delta` e `virginatlantic` (Virgin Atlantic), com cobertura rala, e por `qatar` em rota internacional |
| Detalhe do voo | `get_flight_details` (por `flight_ref`) |
| Busca ao vivo | `live_search`, só com login, com cota da conta e um programa por chamada (tem `smiles`, não tem `azul`). Gasta a cota: usar só perto da emissão ou quando o cache estiver velho |
| Preço de clube | Descontos ligados na conta (`get_pricing_options`), só com login: `miles_price` já vem com eles, e o preço cheio fica em `base_miles_price`. Sem login, o preço é o cheio (armadilha 47) |
| Reserva | Não faz (`get_capabilities` devolve `booking: false`) |

A resposta é cortada em 50 e ordenada por milhas: com programas definidos, filtre por eles na primeira chamada (armadilha 20). A página seguinte (`offset` com o `next_offset`) conta como outra chamada: use quando o filtro já está justo e ainda falta resultado.

Pela ponte de terminal (`scripts/ponte_mcp.py seats-aero ...`) a sessão é sempre anônima, porque a ponte não faz login. Sem login existem 8 ferramentas: `get_capabilities`, `get_flights`, `get_flight_details`, `search_airports`, `list_routes`, `list_transfer_partners`, `list_transfer_program_mileage_programs` e `search_help_docs`.

## Recorte por banco

**`transfer_partners`** no `get_flights` (tem `livelo` e `esfera`): recorta pelos programas que o seats.aero acha que cada banco alcança, e esse mapa é incompleto. Em 2026-11-07, a Livelo saiu sem Iberia e sem Qatar; em 2026-12-24 já tinha a Qatar, e seguia sem Iberia, British e Copa (armadilha 25). Use depois da busca por programa, como conferência; ausência nesse recorte não prova que o banco não transfere.

**`list_transfer_program_mileage_programs`** com `transfer_program` (`livelo` ou `esfera`), com ou sem login: devolve pra quais programas o banco transfere e a proporção, em `base_ratio`. O número é ao contrário do que o app do banco mostra: quantas milhas cada ponto vira. `0.3333` é 3 pontos por milha; `0.2857`, 3,5; `1`, 1 por 1. O `scripts/milheiro.py --banco` aceita os dois jeitos. O número pode estar velho (armadilha 46): proporção e mínimo com data e fonte estão em `references/fatos-programas.md`, seção Antes de transferir, e a última palavra é a do app do banco. Bônus não aparece aqui.

## Só com login

- **`get_booking_options(flight_ref, seats)`**: outros programas que emitem o mesmo voo, com preço confirmado ou estimativa da tabela. Estimativa não é disponibilidade; preço confirmado (`estimate: false`) do mesmo programa vence a estimativa. `taxCost` vem em centésimos de `taxCurrency` (1250 = US$ 12,50), e ausente ou zero é taxa desconhecida. Uso no Passo 7A e na armadilha 34.
- **`find_deals`**: amostra de achados pra inspiração. Nunca vira opção sem `get_flights` na rota e na data.
- **`create_alert`, `list_active_alerts`, `expire_alert`**: alerta de disponibilidade com filtro por voo, cabine e classe; o contínuo é só por e-mail. Criar só quando a pessoa pedir, conferindo `list_active_alerts` antes pra não duplicar.

## Avisos por resultado

`unknown_seat_count` (armadilha 16), `unknown_taxes` (armadilha 17), `stale` (foto velha pelo critério do servidor; em 2026-11-09 veio com `minutes_old` a partir de 8 mil) e `mixed_cabin` quando `min_cabin_pct` fica abaixo de 100 (trecho em cabine inferior: avisar a pessoa).
