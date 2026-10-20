# Auditoria funcional e científica — M.J. Structural Tools v1.2 Final 0.1

**Data:** 20 de outubro de 2026  
**Edição auditada:** versão Final 0.1 recebida, confrontada com os seis relatórios PDF e com o ficheiro `20261013 Modelos FlexaoSimples e Composta v2(2).xlsx`.

## Âmbito

- Dimensionamento da viga simplesmente e duplamente armada.
- Momento resistente da viga para áreas de armadura introduzidas pelo utilizador.
- Dimensionamento do pilar em flexão composta com compressão.
- Resultados, estados de verificação, memória de cálculo, gráficos e consistência do cartão «Resultado final» na interface e nos relatórios PDF.
- Esta auditoria **não altera os motores de cálculo** e **não reabre a paginação** dos relatórios.

## Conferência dos seis documentos

| Documento | Parâmetros principais | Valores publicados | Valores reproduzidos pelo motor | Referência de conferência |
|---|---|---|---|---|
| `relatorio_viga_dimensionamento_12.pdf` | b=25 cm; h=50 cm; d=45 cm; C30/37; αcc=1; MEd=250 kNm | Ast,req=14,93 cm²; Asc,req=0; X=16,23 cm | Ast,req=14,9320356 cm²; X=16,2304735 cm | Excel `FSA_Dim1` |
| `relatorio_viga_dimensionamento_13.pdf` | b=30 cm; h=60 cm; d=53 cm; C30/37; αcc=1; MEd=800 kNm | Ast,req=41,45 cm²; Asc,req=15,12 cm²; X=23,85 cm | Ast,req=41,453896; Asc,req=15,123496 cm²; X=23,85 cm | Excel `FDA_Dim3` |
| `relatorio_viga_momento_resistente_15(1).pdf` | b=25 cm; d=45 cm; Ast=30 cm²; C30/37 | MRd=387,36 kNm; X/d=0,64 | MRd=387,3610664 kNm; X=28,9909495 cm | Excel `FSA_Res2` |
| `relatorio_viga_momento_resistente_16(1).pdf` | b=28 cm; d=51 cm; Ast=24,10 cm²; Asc=6,28 cm²; a′=5 cm; C25/30; αcc=0,85 | MRd=445,07 kNm; X/d=0,48 | MRd=445,0725644 kNm; X=24,4154183 cm | Excel `FDA_Res1` |
| `relatorio_pilar_17(1).pdf` | b=30 cm; h=40 cm; d=34 cm; a′=8 cm; NEd=1100 kN; MEd=230 kNm | Asc,req=18,49 cm²; Ast,req=8,91 cm²; As=27,41 cm²; X=20,97 cm | Asc,req=18,4924512; Ast,req=8,914787; As=27,4072382 cm²; X=20,9731801 cm | Excel `FC1`: grelha nas proximidades de X=21 cm, compatível |
| `relatorio_pilar_20.pdf` | b=40 cm; h=60 cm; d=54 cm; a′=6 cm; NEd=1000 kN; MEd=500 kNm | Asc,req=0; Ast,req=14,62 cm²; X=21,91 cm | Asc,req=0; Ast,req=14,6244505 cm²; X=21,9086474 cm | Excel `FC2`: fronteira Asc=0 situada entre pontos da grelha |

A correspondência com o Excel é **direta** nos quatro casos de viga/momento resistente indicados. Para os pilares, o Excel contém uma grelha de valores de X; a posição contínua ótima do motor não coincide necessariamente com uma linha da grelha, pelo que esta comparação é de coerência e não uma reprodução exata de cada célula.

## Observações científicas

1. **Modelos constitutivos.** Os gráficos apresentam a referência bilinear do betão com εc3 e εcu3; a resultante do betão é calculada pelo bloco retangular equivalente. As duas representações encontram-se devidamente distinguidas na legenda.
2. **Equilíbrio de forças.** Nos exercícios analisados, os resíduos axiais calculados são nulos à precisão apresentada. Os momentos do pilar foram igualmente verificados no equilíbrio interno.
3. **Momento resistente 15.** O aço tracionado permanece em regime elástico (X/d ≈ 0,644). O Excel `FSA_Res2` assinala como inválida a fórmula que assumiria cedência e apresenta o valor apropriado de MRd ≈ 387,361 kNm, coincidente com o relatório.
4. **Ductilidade.** Os relatórios de MRd 15 e 16 apresentam X/d superior ao limite de 0,45. A aplicação informa corretamente a condição não satisfeita. O valor resistente calculado, por si só, **não equivale a uma aprovação regulamentar global** da secção.
5. **Arredondamentos.** Na viga 13, 41,45 + 15,12 = 56,57 cm² quando se somam os números exibidos, enquanto o total é 56,58 cm² com os valores internos. O mesmo se verifica no pilar 17 (18,49 + 8,91 vs. 27,41 cm²). Esta diferença de 0,01 cm² é explicada pela convenção de arredondamento e não constitui um erro de equilíbrio.
6. **Pilar FC2.** Quando Asc,req=0, a extensão na posição superior continua a ser uma referência geométrica da compatibilidade; não representa uma armadura comprimida instalada.
7. **Comparação de capturas.** Os resultados das capturas de interface pertencem a combinações de dados diferentes dos seis PDF. Não é correto interpretar números distintos entre estes conjuntos como divergência sem igualar previamente os dados de entrada.

## Anomalia visual confirmada e corrigida

Os cartões «Resultado final» utilizavam uma borda âmbar no dimensionamento da viga e do pilar, enquanto o momento resistente tinha borda verde. Além disso, a viga usava um ícone de exclamação e o pilar um ícone de confirmação, ambos na cor âmbar.

- A borda e o ícone dos três cartões passaram a ser **verdes** sempre que o cálculo é concluído sem erro.
- Nos relatórios PDF, os três cartões passaram a apresentar o mesmo tratamento verde, incluindo a borda lateral.
- A classe/estado interno `Parcial` **permanece** para distinguir o dimensionamento das áreas requeridas de um estado resistente calculado com áreas introduzidas. Não houve reclassificação matemática dos resultados.
- Os avisos de ductilidade, cedência e verificações não satisfeitas permanecem nos locais próprios e não são suprimidos pela nova cor do cartão.

## Testes e limitações

- [x] 29 testes independentes aprovados (27 de referência + 2 novos).
- [x] Regressões específicas dos seis relatórios incluídas no **mesmo** `calculos/tests.py`.
- [x] Verificação estática da uniformização visual dos templates e CSS.
- [x] Visualização de controlo do estilo de cartão PDF em WeasyPrint; não substitui um relatório completo exportado pelo Django.
- [x] Comparação estrutural do código dos serviços matemáticos com a versão recebida: **idêntico**.
- [x] Verificação da sintaxe dos módulos Python alterados.
- [ ] Executar os **37 testes completos Django** no Windows (contagem esperada).
- [ ] Confirmar as cores no navegador e em novos relatórios PDF gerados pela versão corrigida.

### Procedimentos de verificação

```powershell
python manage.py check
python manage.py test
python manage.py runserver
```

Confirmar no navegador que os cartões de dimensionamento de viga, pilar e momento resistente estão verdes, que os avisos específicos mantêm a sua própria semântica, e que os relatórios atualizados reproduzem a mesma apresentação.
