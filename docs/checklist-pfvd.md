# Checklist da PFVD: o que falta

Projeto Final de Visualização de Dados (PFVD), GDCOC0096, Prof. Gustavo Oliveira.
Peso na nota final: **40%** (NF = 0,3 ACVD + 0,3 ECVD + 0,4 PFVD).

## Como a PFVD é avaliada

Segundo o sílabo, a PFVD deve **propor um produto de visualização com solução aplicada a um nicho de mercado, essencialmente baseado no ECVD**. Os entregáveis possíveis são relatórios, laudos automatizados, dashboards ou projetos visuais aplicados.

São quatro critérios, de 0 a 10 cada, com pesos iguais:

| Critério                       | O que conta                                                                      | Para tirar 9–10                                                                                                                 |
| ------------------------------- | -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **C1 Contextualização** | Problema realista, área do conhecimento, motivação e relevância              | Situação real ou factual, com **aplicabilidade claramente viável**                                                      |
| **C2 Modelagem**          | Procedimento teórico do modelo referencial que gera as representações visuais | Domínio pleno, com argumentos sólidos e consistentes                                                                           |
| **C3 Implementação**    | Código, protocolos de dados e ferramentas                                       | Implementação descrita com detalhe, legível e **sem erros de grande impacto**                                           |
| **C4 Apresentação**     | Discurso e visuais equilibrados; defesa dos resultados                           | Tema compreensível, **reprodutível**, vocabulário acessível e **resposta imediata sobre o papel de cada membro** |

## Ponto de partida

O que já está pronto e não precisa ser refeito:

- [X] Tema no exemplo exato da categoria *explicativo* do sílabo ("datavis aplicado a clubes esportivos … contratação de novo jogador")
- [X] Pipeline de dados: junção FBref + Transfermarkt, nota por posição e modelo de preço esperado
- [X] Dashboard em Streamlit com 4 abas e filtros de clube, posição e orçamento
- [X] Três figuras estáticas, refeitas segundo boas práticas no PR #2
- [X] Testes automatizados
- [X] Artigo e slides da ECVD

A PFVD transforma esse estudo de caso em **produto**. O que falta é principalmente contexto, rigor exposto, reprodutibilidade e preparação da defesa.

> Legenda: 🔒 precisa dos dados · 🧑‍🏫 confirmar com o professor

---

C1. Contextualização: problema real com aplicação viável

Hoje o contexto se resume a "um clube com dinheiro curto". Para chegar ao nível Experiente, é preciso situar o problema no mundo real.

- [ ] **Contextualizar a área:** análise de desempenho e recrutamento orientado por dados no futebol. Mostrar que clubes, consultorias e plataformas de *scouting* já usam isso e que o tema é atual.
- [ ] **Justificar a escolha do Brentford:** é um clube de orçamento menor na Premier League, conhecido publicamente por usar dados no recrutamento. Buscar e citar uma fonte confiável para isso.
- [ ] **Definir o usuário do produto:** por exemplo, um analista de *scouting* ou diretor de futebol de um clube médio. Dizer o que ele faz hoje sem o produto e quanto tempo isso leva.
- [ ] **Posicionar o produto no mercado:** comparar com ferramentas existentes de *scouting* e análise (o que elas fazem, quanto custam, por que um clube pequeno pode não ter acesso) e dizer qual é o diferencial: regras de decisão visíveis e orçamento como filtro.
- [ ] **Mostrar a viabilidade de forma concreta**, porque "claramente viável" é o que separa a nota 9–10 da nota 6–8:
  - [ ] Plano de dados: de onde vêm os dados, com que frequência são atualizados e qual o custo
  - [ ] Verificar os **termos de uso** do FBref e do Transfermarkt. Esse ponto está pendente no README, no artigo e nos slides. Registrar o que é permitido e, se o uso direto não for, qual a alternativa (fonte licenciada, dados próprios do clube etc.)
  - [ ] Como o produto seria usado: em que momento da janela de transferências e antes ou depois da análise de vídeo
  - [ ] Como escalaria: outras ligas, outras temporadas, outros clubes
- [ ] 🔒 **Validação retrospectiva (opcional, mas forte):** verificar se os jogadores indicados, ou perfis parecidos, foram de fato contratados ou valorizados depois. Isso aproxima o produto de uma situação factual.

---

## C2. Modelagem: o modelo referencial e o raciocínio visual

O modelo existe no código, mas está pouco exposto. A banca precisa ver a teoria por trás de cada escolha.

### Modelo de dados

- [ ] Explicar a **nota**: métricas por 90 minutos, padronização dentro da posição, pesos e escala (50 = média, 20 pontos = 1 desvio-padrão). Citar a origem dos pesos (projeto Esportes-2025/TAIL) e justificar por que essas métricas valem para cada posição.
- [ ] Explicar o **modelo de preço**: `log10(valor) = nota + idade + idade² + posição`. Justificar o log (assimetria) e o termo quadrático da idade.
- [ ] Explicar as **três regras de indicação**, inclusive por que o desconto precisa superar o erro típico do modelo (1,68×).
- [ ] Explicar o **percentil** usado na comparação (por que percentil em vez de valor bruto ou z-score).
- [ ] 🔒 **Análise de sensibilidade**, para mostrar rigor:
  - [ ] Diagnóstico da lateral entre −2,3 e −14,2 conforme quem conta como lateral. Hoje só aparece no README e precisa ir para a apresentação ou o relatório.
  - [ ] Robustez dos pesos: o código já calcula `equal_weight_rank_agreement` ([src/rating.py](../src/rating.py)), mas o resultado não é reportado.
  - [ ] Indicados com outros orçamentos (por exemplo €15, €25 e €40 mi)
- [ ] Assumir as limitações do modelo **com números**: R² de 55%, idade sozinha explica 47% e a nota não acompanha o preço em goleiros, zagueiros e volantes.

### Modelo visual

- [ ] Abstração de dados e tarefas (o quê, por quê e como, em Munzner): para cada tela, qual tarefa do usuário ela resolve (comparar com a distribuição, encontrar destaques, medir a diferença).
- [ ] Justificar marcas e canais com a hierarquia de Cleveland & McGill. A tabela de mapeamento do artigo já começa isso; é preciso estendê-la ao dashboard (radar, cartões, barras de percentil).
- [ ] Justificar a **interação**: filtros, ordem das abas como narrativa e "ver como tabela" como acessibilidade.
- [ ] Justificar o **radar**, que é um gráfico controverso: por que foi mantido, as limitações dele e por que o *dumbbell* é o gráfico principal.
- [ ] Mostrar a **incerteza** onde ela existe. Hoje nenhum gráfico mostra o erro do preço esperado, embora o próprio artigo diga que os gráficos não podem sugerir mais certeza do que os dados têm (ver C3).
- [ ] Ampliar a fundamentação com a **bibliografia do curso**, que hoje não é citada:
  - [ ] Knaflic, *Storytelling com dados*: para a narrativa em três perguntas e os títulos que afirmam a conclusão
  - [ ] Few, *Show Me the Numbers*, e Wexler et al., *The Big Book of Dashboards*: para o desenho do dashboard
  - [ ] Cairo, *The Functional Art*, e Kirk, *Data Visualisation*: para as escolhas de forma e a honestidade gráfica
  - [ ] Site do curso: https://gcpeixoto.github.io/DATAVIZ

---

## C3. Implementação: código, dados e ferramentas

O nível Experiente exige implementação detalhada, legível e **sem erros de grande impacto**. Também é aqui que entra a reprodutibilidade, que o C4 cobra.

### Reprodutibilidade e acesso

- [ ] **Publicar o dashboard** (por exemplo no Streamlit Community Cloud) e colocar o link no README e nos slides
  - [ ] Decidir como os dados entram no deploy, o que depende dos termos de uso (C1)
  - [ ] Plano B se não puder publicar com os dados reais: vídeo da demonstração e/ou base de demonstração
- [ ] **Vídeo curto da demonstração** (2–3 min), como reserva para o caso de a internet ou o deploy falharem na apresentação
- [ ] Garantir que qualquer pessoa consiga rodar o projeto do zero seguindo o README. Testar numa máquina limpa 🔒
- [ ] Versionar o `facts.json` ou documentar como cada número citado foi gerado. Hoje o arquivo está no `.gitignore` e os números não são rastreáveis.
- [ ] Rodar `uv run python -m pytest` com os dados e garantir que tudo passa 🔒

### Organização do repositório

- [ ] Unificar as pastas `artigo/` e `article/`. Hoje o LaTeX aponta para `../article/figures`.
- [ ] Decidir se `presentation/` entra no repositório. Está no `.gitignore`, e os slides finais provavelmente precisam ser entregues.
- [ ] Adicionar ao README um diagrama ou descrição do fluxo `dados brutos → prepare → rating → charts → app`

### Correções e melhorias nos gráficos

- [ ] **Incerteza no preço esperado:** desenhar a faixa de erro (÷1,68 a ×1,68) no gráfico de mercado e nas barras dos slides. Para Spence, por exemplo, a faixa vai de cerca de €25 a €70 mi. Os €20 mi continuam abaixo, então o argumento fica mais forte.
- [ ] 🔒 Regenerar as figuras com `src.export_figures` depois das mudanças
- [ ] 🔒 Testar o dashboard com outros clubes e posições para encontrar casos quebrados (posição sem indicados, clube com um único jogador na posição etc.)

### Descrever a implementação (para os slides ou o relatório)

- [ ] Ferramentas e por que cada uma foi escolhida: pandas, Plotly, Streamlit, rapidfuzz, kaleido e uv
- [ ] Protocolo da junção FBref ↔ Transfermarkt: nome parecido + mesmo ano de nascimento + uso único de cada registro. 🔒 Informar a taxa de junção e um exemplo de caso difícil.
- [ ] Mostrar 1 ou 2 trechos de código-chave (por exemplo a regra de indicação em `shortlist` e o desenho do traço de desconto), para demonstrar domínio do código e não cópia
- [ ] Mencionar os testes automatizados e o que eles cobrem

---

## C4. Apresentação: defesa clara, reprodutível e com papéis definidos

### Papel de cada membro

O barema cobra isso explicitamente: o grupo precisa responder **prontamente** quem fez o quê.

- [ ] Preencher a tabela abaixo e colocar uma versão resumida num slide
- [ ] Cada membro consegue explicar a sua parte **e** dizer em uma frase o que os outros fizeram

| Membro                                 | Responsabilidades no projeto | Parte que apresenta |
| -------------------------------------- | ---------------------------- | ------------------- |
| Carlos Vitor Freitas Santos            |                              |                     |
| Gabriele Targino Eugenio Soares Chaves |                              |                     |
| Pedro Santana Raposo                   |                              |                     |
| Wesley Henrique da Silva Vieira        |                              |                     |

> Dica: o histórico do git ajuda a lembrar. Carlos fez o dashboard inicial e o link dos dados, Wesley fez o PR de boas práticas e Gabriele escreveu o artigo da ECVD.

### Correções nos slides da ECVD antes de reaproveitar

- [ ] **Slide "Os dados" (círculos 353 → 155 → 139):** as áreas não são proporcionais aos valores. O círculo de 139 tem cerca de 26% da área do maior e deveria ter 39%. Trocar por barras ou redesenhar com área proporcional.
- [ ] **Slide "O preço compensa?" (barras):** acrescentar a faixa de incerteza do preço esperado (ver C3)
- [ ] **Slide do campo:** o rótulo "Atacante +3,4" não bate com "Meia-atacante / atacante" usado no gráfico
- [ ] **Identidade visual:** o dashboard é verde-escuro, o artigo é claro e os slides são pretos com azul. Escolher uma paleta principal, ou pelo menos manter as cores dos papéis (clube = azul ◆, indicado = laranja ●, liga = cinza) iguais em tudo.

### Novos conteúdos para a PFVD

- [ ] Slide de contexto e mercado (C1): o problema real, o usuário e as alternativas existentes
- [ ] Slide da modelagem (C2): nota, preço esperado e regras, num diagrama simples
- [ ] Slide de sensibilidade e limitações, com números
- [ ] Slide de implementação (C3): arquitetura e ferramentas
- [ ] **Demonstração ao vivo do dashboard**, com um roteiro fixo:
  1. Brentford → diagnóstico → lateral
  2. Mercado com €25 mi → Spence e Williams
  3. Decisão: Spence × Ajer
  4. Mudar o orçamento ou o clube para mostrar que o produto serve para outros casos
- [ ] Slide de viabilidade e próximos passos
- [ ] Slide de papéis da equipe

### Ensaio

- [ ] Ensaiar com cronômetro dentro do tempo definido 🧑‍🏫
- [ ] Ensaiar respostas para perguntas prováveis:
  - Por que esses pesos na nota? E se forem iguais?
  - O modelo explica só 55% do preço. Dá para confiar?
  - O diagnóstico da lateral usa dois jogadores. Isso é robusto?
  - Por que radar, se ele é criticado na literatura?
  - Por que escala log no valor de mercado?
  - Os dados podem ser usados comercialmente?
  - O que cada um de vocês fez?
- [ ] Revisar ortografia e coerência de todos os textos (slides, dashboard, README)

---

## Ordem sugerida

| Prioridade | Item                                                       | Critério | Precisa dos dados? |
| ---------- | ---------------------------------------------------------- | --------- | ------------------ |
| 1          | Confirmar formato, data e entrega com o professor          | Todos     | Não               |
| 2          | Tabela de papéis da equipe                                | C4        | Não               |
| 3          | Contexto, usuário, mercado e viabilidade                  | C1        | Não               |
| 4          | Verificar os termos de uso das fontes                      | C1, C3    | Não               |
| 5          | Corrigir os slides (círculos, rótulo, identidade visual) | C4        | Não               |
| 6          | Faixa de incerteza no preço esperado (código)            | C2, C3    | Para testar        |
| 7          | Análise de sensibilidade (lateral, pesos, orçamento)     | C2        | Sim                |
| 8          | Deploy + vídeo de reserva                                 | C3, C4    | Sim                |
| 9          | Slides novos + roteiro da demonstração                   | C4        | Parcial            |
| 10         | Ensaio com perguntas                                       | C4        | Não               |
