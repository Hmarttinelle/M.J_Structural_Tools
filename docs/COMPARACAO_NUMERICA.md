# Comparação numérica — versão de referência e versão revista

Os valores abaixo foram extraídos diretamente dos motores nas duas versões, sem arredondamento prévio. A comparação utilizou as mesmas entradas em cada execução.

| Cenário | Grandeza | Versão anterior | Versão revista | Diferença |
|---|---|---:|---:|---:|
| pilar_1 | `As_req_cm2` | 27,40723819 | 27,40723819 | 0,00000000 |
| pilar_1 | `Asc_req_cm2` | 18,49245123 | 18,49245123 | 0,00000000 |
| pilar_1 | `Ast_req_cm2` | 8,91478696 | 8,91478696 | 0,00000000 |
| pilar_1 | `X_cm` | 20,97318008 | 20,97318008 | 0,00000000 |
| pilar_2 | `As_req_cm2` | 14,62445053 | 14,62445053 | 0,00000000 |
| pilar_2 | `Asc_req_cm2` | 0,00000000 | 0,00000000 | 0,00000000 |
| pilar_2 | `Ast_req_cm2` | 14,62445053 | 14,62445053 | 0,00000000 |
| pilar_2 | `X_cm` | 21,90864744 | 21,90864744 | 0,00000000 |
| viga_dim_1 | `Asc_req_cm2` | 0,00000000 | 0,00000000 | 0,00000000 |
| viga_dim_1 | `Ast_req_cm2` | 14,93203563 | 14,93203563 | 0,00000000 |
| viga_dim_1 | `X_cm` | 16,23047352 | 16,23047352 | 0,00000000 |
| viga_dim_2 | `Asc_req_cm2` | 0,00000000 | 0,00000000 | 0,00000000 |
| viga_dim_2 | `Ast_req_cm2` | 11,41974125 | 11,41974125 | 0,00000000 |
| viga_dim_2 | `X_cm` | 16,84990348 | 16,84990348 | 0,00000000 |
| viga_dim_3 | `Asc_req_cm2` | 15,12349600 | 15,12349600 | 0,00000000 |
| viga_dim_3 | `Ast_req_cm2` | 41,45389600 | 41,45389600 | 0,00000000 |
| viga_dim_3 | `X_cm` | 23,85000000 | 23,85000000 | 0,00000000 |
| viga_dim_4 | `Asc_req_cm2` | 4,39328591 | 4,39328591 | 0,00000000 |
| viga_dim_4 | `Ast_req_cm2` | 17,81240591 | 17,81240591 | 0,00000000 |
| viga_dim_4 | `X_cm` | 19,80000000 | 19,80000000 | 0,00000000 |
| viga_dim_5 | `Asc_req_cm2` | 13,47428571 | 13,47428571 | 0,00000000 |
| viga_dim_5 | `Ast_req_cm2` | 45,17200000 | 45,17200000 | 0,00000000 |
| viga_dim_5 | `X_cm` | 22,50000000 | 22,50000000 | 0,00000000 |
| viga_res_1 | `M_Rd_kNm` | 445,07256438 | 445,07256438 | 0,00000000 |
| viga_res_1 | `X_cm` | 24,41541834 | 24,41541834 | 0,00000000 |
| viga_res_1 | `residual_N_kN` | 0,00000000 | 0,00000000 | 0,00000000 |
| viga_res_2 | `M_Rd_kNm` | 798,70069313 | 798,70069313 | 0,00000000 |
| viga_res_2 | `X_cm` | 32,24637681 | 32,24637681 | 0,00000000 |
| viga_res_2 | `residual_N_kN` | -0,00000000 | -0,00000000 | 0,00000000 |
| viga_res_3 | `M_Rd_kNm` | 828,10578969 | 828,10578969 | 0,00000000 |
| viga_res_3 | `X_cm` | 35,38950409 | 35,38950409 | 0,00000000 |
| viga_res_3 | `residual_N_kN` | 0,00000001 | 0,00000001 | 0,00000000 |

**Interpretação:** a igualdade numérica dos casos analisados comprova a ausência de alterações nos resultados desses exercícios. Não demonstra, isoladamente, a correção de todos os estados possíveis.

Os ensaios de referência estão reunidos no ficheiro único `calculos/tests.py`.
