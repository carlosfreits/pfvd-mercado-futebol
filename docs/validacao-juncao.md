# Conferência manual da junção FBref ↔ Transfermarkt

Etapa 3 do [plano](plano-pfvd.md). Este documento registra como a precisão da junção (`src/transfermarkt.py`, `link_players`) foi conferida e o resultado.

## Método

- **Base:** `data/processed/tm_links.csv` gerado por `uv run python -m src.prepare`, com 4.095 ligações: 3.167 de confiança alta e 928 de confiança média.
- **Amostra:** 100 ligações sorteadas com `random_state=11`, sendo 60 de confiança alta e 40 de confiança média. A confiança média entra em proporção maior porque reúne as ligações mais arriscadas: nome não idêntico, ano aproximado pela idade ou nome contido em outro.
- **Conferência:** para cada par, foram comparados nome, ano de nascimento, nacionalidade, posição e coerência entre o último clube no FBref e o clube atual no Transfermarkt (uma transferência posterior é esperada, já que o Transfermarkt é de 2025).
- **Quem conferiu:** Claude (assistente de IA), com conhecimento público sobre os jogadores. A conferência não substitui a de um especialista, mas cada linha pode ser revista na tabela abaixo.

## Resultado

**100 de 100 ligações corretas.** Com zero erros em 100, a regra de três indica que a taxa de erro da junção provavelmente fica abaixo de 3%, com 95% de confiança.

Observações:

- As diferenças de nacionalidade são de dupla nacionalidade ou território: Defrel (Martinica/França), Redan (Países Baixos/Suriname) e El Aynaoui (França/Marrocos).
- As diferenças de um ano no nascimento só aparecem no formato português, em que o ano é aproximado pela idade (Sano, Akpom, Koffi).
- A conferência mede só a **precisão**: se cada ligação feita está certa. A **cobertura** é medida à parte, no `coverage.json`.

## Amostra conferida

| # | Confiança | FBref: jogador, nascimento, país, último clube | Transfermarkt: jogador, nascimento, país, clube atual | Correta? |
|---|---|---|---|---|
| 1 | alta | Diego Rico, 1993, ESP, Getafe (2024) | Diego Rico, 1993, Spain, Getafe | sim |
| 2 | alta | Jakub Stolarczyk, 2000, POL, Leicester City (2024) | Jakub Stolarczyk, 2000, Poland, Leicester | sim |
| 3 | alta | Burak Yılmaz, 1985, TUR, Lille (2021) | Burak Yılmaz, 1985, Türkiye, Retired | sim |
| 4 | alta | Pol Lirola, 1997, ESP, Marseille (2024) | Pol Lirola, 1997, Spain, Marseille | sim |
| 5 | alta | Germán Pezzella, 1991, ARG, Betis (2023) | Germán Pezzella, 1991, Argentina, River Plate | sim |
| 6 | alta | Andrés Guardado, 1986, MEX, Betis (2023) | Andrés Guardado, 1986, Mexico, Retired | sim |
| 7 | alta | Yacouba Barry, 2002, FRA, Lens (2022) | Yacouba Barry, 2002, France, RWDM Brussels | sim |
| 8 | alta | Tiago Ribeiro, 2002, POR, Valencia (2022) | Tiago Ribeiro, 2002, Portugal, Feirense | sim |
| 9 | alta | Eliot Matazo, 2002, BEL, Monaco (2024) | Eliot Matazo, 2002, Belgium, Hull City | sim |
| 10 | alta | N'Golo Kanté, 1991, FRA, Chelsea (2022) | N'Golo Kanté, 1991, France, Al-Ittihad | sim |
| 11 | alta | Liam Delap, 2003, ENG, Ipswich Town (2024) | Liam Delap, 2003, England, Chelsea | sim |
| 12 | alta | Sacha Boey, 2000, FRA, Bayern Munich (2024) | Sacha Boey, 2000, France, Bayern Munich | sim |
| 13 | alta | Mathis Amougou, 2006, FRA, Saint-Étienne (2024) | Mathis Amougou, 2006, France, R. Strasbourg | sim |
| 14 | alta | Anwar El Ghazi, 1995, NED, Mainz 05 (2023) | Anwar El Ghazi, 1995, Netherlands, Al-Sailiya SC | sim |
| 15 | alta | Jacopo Da Riva, 2000, ITA, Atalanta (2021) | Jacopo Da Riva, 2000, Italy, Al-Ittifaq FC | sim |
| 16 | alta | Pedro, 1987, ESP, Lazio (2024) | Pedro, 1987, Spain, Lazio | sim |
| 17 | alta | Grégoire Defrel, 1991, MTQ, Sassuolo (2023) | Grégoire Defrel, 1991, France, Modena | sim |
| 18 | alta | Jonathan Burkardt, 2000, GER, Mainz 05 (2024) | Jonathan Burkardt, 2000, Germany, Frankfurt | sim |
| 19 | alta | Vitaliy Mykolenko, 1999, UKR, Everton (2024) | Vitaliy Mykolenko, 1999, Ukraine, Everton | sim |
| 20 | alta | Joselito, 2004, ESP, Hellas Verona (2023) | Joselito, 2004, Spain, Perugia | sim |
| 21 | alta | Papu Gómez, 1988, ARG, Monza (2023) | Papu Gómez, 1988, Argentina, Padova | sim |
| 22 | alta | Jadon Sancho, 2000, ENG, Chelsea (2024) | Jadon Sancho, 2000, England, Aston Villa | sim |
| 23 | alta | Peter Pekarík, 1986, SVK, Hertha BSC (2022) | Peter Pekarík, 1986, Slovakia, Hertha BSC II | sim |
| 24 | alta | Brajan Gruda, 2004, GER, Brighton (2024) | Brajan Gruda, 2004, Germany, Brighton | sim |
| 25 | alta | Alexander Hack, 1993, GER, Mainz 05 (2022) | Alexander Hack, 1993, Germany, New York | sim |
| 26 | alta | Krisztofer Horváth, 2002, HUN, Torino (2024) | Krisztofer Horváth, 2002, Hungary, Újpest FC | sim |
| 27 | alta | Alexander Schwolow, 1992, GER, Union Berlin (2024) | Alexander Schwolow, 1992, Germany, Heart of Midl. | sim |
| 28 | alta | Marco Moreno, 2001, ESP, Atlético Madrid (2023) | Marco Moreno, 2001, Spain, SD Eibar | sim |
| 29 | alta | Evan Ferguson, 2004, IRL, Brighton (2024) | Evan Ferguson, 2004, Ireland, Roma | sim |
| 30 | alta | Gonzalo Villar, 1998, ESP, Granada (2023) | Gonzalo Villar, 1998, Spain, Dinamo Zagreb | sim |
| 31 | alta | Yvon Mvogo, 1994, SUI, Lorient (2023) | Yvon Mvogo, 1994, Switzerland, FC Lorient | sim |
| 32 | alta | Emil Holm, 2000, SWE, Bologna (2024) | Emil Holm, 2000, Sweden, Bologna | sim |
| 33 | alta | Léo Rouille, 2004, FRA, Rennes (2022) | Léo Rouillé, 2004, France, Stade Briochin | sim |
| 34 | alta | Dan Nlundulu, 1999, ENG, Southampton (2020) | Dan Nlundulu, 1999, England, St. Mirren | sim |
| 35 | alta | Timo Hübers, 1996, GER, Köln (2023) | Timo Hübers, 1996, Germany, 1.FC Köln | sim |
| 36 | alta | Amadou Onana, 2001, BEL, Aston Villa (2024) | Amadou Onana, 2001, Belgium, Aston Villa | sim |
| 37 | alta | Marco Palestra, 2005, ITA, Atalanta (2024) | Marco Palestra, 2005, Italy, Cagliari | sim |
| 38 | alta | Alberto Soro, 1999, ESP, Granada (2023) | Alberto Soro, 1999, Spain, FC Dinamo | sim |
| 39 | alta | Nathan Zeze, 2005, FRA, Nantes (2024) | Nathan Zézé, 2005, France, NEOM SC | sim |
| 40 | alta | Wout Weghorst, 1992, NED, Hoffenheim (2023) | Wout Weghorst, 1992, Netherlands, Ajax | sim |
| 41 | alta | Omar Marmoush, 1999, EGY, Eint Frankfurt (2024) | Omar Marmoush, 1999, Egypt, Man City | sim |
| 42 | alta | Mario Lemina, 1993, GAB, Wolves (2024) | Mario Lemina, 1993, Gabon, Galatasaray | sim |
| 43 | alta | Daishawn Redan, 2001, NED, Hertha BSC (2020) | Daishawn Redan, 2001, Suriname, KSC Lokeren | sim |
| 44 | alta | Moustapha Cissé, 2003, GUI, Atalanta (2023) | Moustapha Cissé, 2003, Guinea, Atalanta U23 | sim |
| 45 | alta | Jamie Leweling, 2001, GER, Stuttgart (2024) | Jamie Leweling, 2001, Germany, Stuttgart | sim |
| 46 | alta | Hiroki Sakai, 1990, JPN, Marseille (2020) | Hiroki Sakai, 1990, Japan, Auckland FC | sim |
| 47 | alta | Chris Basham, 1988, ENG, Sheffield Utd (2023) | Chris Basham, 1988, England, Retired | sim |
| 48 | alta | Chaka Traorè, 2004, CIV, Milan (2023) | Chaka Traorè, 2004, Cote d'Ivoire, Milan Futuro | sim |
| 49 | alta | Florent Shehu, 2002, SUI, Lazio (2020) | Florent Shehu, 2002, Switzerland, NK Opatija | sim |
| 50 | alta | Armindo Sieb, 2003, GER, Mainz 05 (2024) | Armindo Sieb, 2003, Germany, Mainz | sim |
| 51 | alta | Rodrigo Becão, 1996, BRA, Udinese (2022) | Rodrigo Becão, 1996, Brazil, Fenerbahçe | sim |
| 52 | alta | Junior Ajayi, 2004, CIV, Hellas Verona (2024) | Junior Ajayi, 2004, Cote d'Ivoire, Hellas Verona | sim |
| 53 | alta | Billy Gilmour, 2001, SCO, Napoli (2024) | Billy Gilmour, 2001, Scotland, Napoli | sim |
| 54 | alta | Malo Gusto, 2003, FRA, Chelsea (2024) | Malo Gusto, 2003, France, Chelsea | sim |
| 55 | alta | Sebastian Andersson, 1991, SWE, Köln (2021) | Sebastian Andersson, 1991, Sweden, Retired | sim |
| 56 | alta | Ben Chilwell, 1996, ENG, Crystal Palace (2024) | Ben Chilwell, 1996, England, R. Strasbourg | sim |
| 57 | alta | Yayah Kallon, 2001, SLE, Hellas Verona (2023) | Yayah Kallon, 2001, Sierra Leone, Casertana | sim |
| 58 | alta | Xeka, 1994, POR, Rennes (2022) | Xeka, 1994, Portugal, Estoril | sim |
| 59 | alta | Nicolò Rovella, 2001, ITA, Lazio (2024) | Nicolò Rovella, 2001, Italy, Lazio | sim |
| 60 | alta | Paweł Dawidowicz, 1995, POL, Hellas Verona (2024) | Paweł Dawidowicz, 1995, Poland, Without Club | sim |
| 61 | média | Javi López, 2002, ESP, Real Sociedad (2024) | Javi López, 2002 (aprox.), Espanha, Real Oviedo | sim |
| 62 | média | Fabián Ruiz Peña, 1996, ESP, Paris S-G (2024) | Fabián Ruiz, 1996, Spain, PSG | sim |
| 63 | média | Chris Bedia, 1996, CIV, Union Berlin (2023) | Chris Bedia, 1996 (aprox.), Costa do Marfim, Young Boys | sim |
| 64 | média | Finn Jeltsch, 2006, GER, Stuttgart (2024) | Finn Jeltsch, 2006 (aprox.), Alemanha, Stuttgart | sim |
| 65 | média | Nicola Sansone, 1991, ITA, Lecce (2024) | Nicola Sansone, 1991 (aprox.), Itália, Sem clube | sim |
| 66 | média | Vivaldo Semedo, 2005, POR, Udinese (2023) | Vivaldo Semedo, 2005 (aprox.), Portugal, Watford | sim |
| 67 | média | Kazeem Olaigbe, 2003, BEL, Rennes (2024) | Kazeem Olaigbe, 2003 (aprox.), Bélgica, Trabzonspor | sim |
| 68 | média | Moussa Cissé, 2003, FRA, Stuttgart (2023) | Moussa Cissé, 2003 (aprox.), França, FC Basel | sim |
| 69 | média | Alexander Prass, 2001, AUT, Hoffenheim (2024) | Alexander Prass, 2001 (aprox.), Áustria, Hoffenheim | sim |
| 70 | média | Paul Hennrich, 2005, GER, Hoffenheim (2024) | Paul Hennrich, 2005 (aprox.), Alemanha, Hoffenheim II | sim |
| 71 | média | Adrià Pedrosa, 1998, ESP, Sevilla (2024) | Adrià Pedrosa, 1998 (aprox.), Espanha, Elche | sim |
| 72 | média | Aleksei Miranchuk, 1995, RUS, Atalanta (2023) | Aleksey Miranchuk, 1995, Russia, Atlanta | sim |
| 73 | média | Mandela Keita, 2002, BEL, Parma (2024) | Mandela Keita, 2002 (aprox.), Bélgica, Parma | sim |
| 74 | média | Augusto Owusu, 2005, ITA, Juventus (2024) | Augusto Owusu, 2005 (aprox.), Itália, Juventus U23 | sim |
| 75 | média | Federico Steffanoni, 2008, ITA, Atalanta (2024) | Federico Steffanoni, 2008 (aprox.), Itália, Atalanta U20 | sim |
| 76 | média | Lorenzo Venturino, 2006, ITA, Genoa (2024) | Lorenzo Venturino, 2006 (aprox.), Itália, Genoa | sim |
| 77 | média | Junior Adamu, 2001, AUT, Freiburg (2024) | Junior Adamu, 2001 (aprox.), Áustria, Freiburg | sim |
| 78 | média | Kaishu Sano, 2000, JPN, Mainz 05 (2024) | Kaishu Sano, 2001 (aprox.), Japão, Mainz | sim |
| 79 | média | Roggerio Nyakossi, 2004, SUI, Marseille (2024) | Roggerio Nyakossi, 2004 (aprox.), Suiça, OH Leuven | sim |
| 80 | média | Mattia Esposito, 2006, ITA, Napoli (2024) | Mattia Esposito, 2006 (aprox.), Itália, Team Altamura | sim |
| 81 | média | Matteo Bassi, 2004, ITA, Udinese (2022) | Matteo Bassi, 2004 (aprox.), Itália, Virtus Verona | sim |
| 82 | média | Oluwaseun Ogbemudia, 2006, GER, Union Berlin (2024) | Oluwaseun Ogbemudia, 2006 (aprox.), Alemanha, Union Berlim | sim |
| 83 | média | Marko Mladenović, 2005, SRB, Eint Frankfurt (2023) | Marko Mladenovic, 2005 (aprox.), Sérvia, Vojvodina | sim |
| 84 | média | Tomás Palacios, 2003, ARG, Inter (2024) | Tomás Palacios, 2003 (aprox.), Argentina, Inter | sim |
| 85 | média | Attila Szalai, 1998, HUN, Hoffenheim (2024) | Attila Szalai, 1998 (aprox.), Hungria, Kasimpasa | sim |
| 86 | média | Panos Katseris, 2001, GRE, Lorient (2023) | Panos Katseris, 2001 (aprox.), Grécia, FC Lorient | sim |
| 87 | média | Răzvan Marin, 1996, ROU, Cagliari (2024) | Răzvan Marin, 1996 (aprox.), Roménia, AEK Atenas | sim |
| 88 | média | Chuba Akpom, 1995, ENG, Lille (2024) | Chuba Akpom, 1996 (aprox.), Inglaterra, Ipswich | sim |
| 89 | média | Fabrizio Angileri, 1994, ARG, Getafe (2023) | Fabrizio Angileri, 1994 (aprox.), Argentina, Corinthians | sim |
| 90 | média | Rayan Bamba, 2004, FRA, Rennes (2023) | Rayan Bamba, 2004 (aprox.), França, AS Nancy | sim |
| 91 | média | Yeremi Pino, 2002, ESP, Villarreal (2024) | Yéremy Pino, 2002, Spain, Crystal Palace | sim |
| 92 | média | Sergi Cardona, 1999, ESP, Villarreal (2024) | Sergi Cardona, 1999 (aprox.), Espanha, Villarreal | sim |
| 93 | média | Bazoumana Touré, 2006, CIV, Hoffenheim (2024) | Bazoumana Touré, 2006 (aprox.), Costa do Marfim, Hoffenheim | sim |
| 94 | média | Mika Baur, 2004, GER, Freiburg (2023) | Mika Baur, 2004 (aprox.), Alemanha, Paderborn | sim |
| 95 | média | Mark McKenzie, 1999, USA, Toulouse (2024) | Mark McKenzie, 1999 (aprox.), Estados Unidos, Toulouse | sim |
| 96 | média | Noah Pesch, 2005, CRO, Gladbach (2024) | Noah Pesch, 2005 (aprox.), Croácia, Magdeburgo | sim |
| 97 | média | Daniel Kyereh, 1996, GHA, Freiburg (2022) | Daniel-Kofi Kyereh, 1996, Ghana, Freiburg | sim |
| 98 | média | Hervé Koffi, 1996, BFA, Lens (2024) | Hervé Koffi, 1997 (aprox.), Burkina Faso, Angers | sim |
| 99 | média | Neil El Aynaoui, 2001, FRA, Lens (2024) | Neil El Aynaoui, 2001 (aprox.), Marrocos, Roma | sim |
| 100 | média | Fabian Rüdlin, 1997, GER, Freiburg (2023) | Fabian Rüdlin, 1997 (aprox.), Alemanha, SC Freiburg II | sim |
