# Compilador manual: léxico, sintático LL(1), semântico e TAC

Equipe: **Bruno Costa Diniz Leandro e Joao Victor Silva Franca**.

Continuação em Python dos Trabalhos 1 e 2, sem geradores automáticos. Recebe
um arquivo `.java` da linguagem simplificada do enunciado e apresenta:

- Validação léxica e sintática LL(1).
- Tabela das variáveis declaradas com `lexema`, `type`, `width` e `offset`.
- Veredito semântico e erros com linha e coluna.
- Código de três endereços (TAC), somente se todas as etapas forem aprovadas.
- Quádruplas como diferencial opcional de saída.

## Execução

Requer **Python 3.10 ou superior**, sem dependências externas. Abra o terminal
na raiz do projeto e execute os três exemplos obrigatórios:

```powershell
python main.py exemplos/Exemplo1_SucessoTAC.java --quadruplas
python main.py exemplos/Exemplo2_ErroEscopo.java
python main.py exemplos/Exemplo3_ErroTipos.java
```

A compilação completa é o comportamento padrão. O processo retorna código `0`
quando aprovado e `1` quando encontra erros no programa.

Opções para demonstrar as etapas anteriores:

```powershell
# Compilação completa, incluindo FIRST/FOLLOW, tabela M e trace da pilha LL(1)
python main.py exemplos/Exemplo1_SucessoTAC.java --sintatico

# Tokens e tabela léxica, além da compilação completa
python main.py exemplos/Exemplo4_Char.java --tokens

# Somente o léxico do Trabalho 1 e visualização dos dois buffers
python main.py exemplos/correto.java --lexico --buffer-size 16 --buffer-view

# Exemplos de erros sintáticos do Trabalho 2, mantidos no projeto
python main.py exemplos/Exemplo2_ErroTabela.java --sintatico
python main.py exemplos/Exemplo3_ErroPilha.java --sintatico
```

## Resultados dos exemplos obrigatórios

### Exemplo 1: aprovado

| Lexema | Type | Width (bytes) | Offset |
| --- | --- | --- | --- |
| a | int | 4 | 0 |
| b | int | 4 | 4 |
| resultado | float | 8 | 8 |

Offset final: **16 bytes**. O TAC reproduz o exemplo do enunciado:

```text
a = 10
t1 = a + 5
t2 = t1 * 2
b = t2
t3 = b > 20
if False t3 goto L1
t4 = float(b)
t5 = t4 / 2.5
resultado = t5
goto L2
L1:
t6 = a - 1
t7 = float(t6)
resultado = t7
L2:
```

### Exemplo 2: reprovado por declaração/escopo

- Redeclaração de `a` em `float a;`.
- Uso de `b` antes de uma declaração.

A primeira declaração de `a` permanece com tipo `int`, largura 4 e offset 0.
A redeclaração não ocupa memória. Não há TAC nem quádruplas.

### Exemplo 3: reprovado por tipos

- Estreitamento inválido: `x` é `int` e recebe o literal `float` `10.5`.
- Atribuição incompatível: `y` é `char` e recebe `2 * x`, cujo tipo é `int`.

Os dois erros são apresentados na mesma execução. Não há TAC nem quádruplas.

## Organização do código e SDT

| Arquivo | Responsabilidade |
| --- | --- |
| `buffer.py` | Leitura com dois buffers do Trabalho 1 |
| `token_model.py` | Tipos e posições dos tokens |
| `lexer.py` | Reconhecimento manual de tokens e erros léxicos |
| `symbol_table.py` | Identificadores léxicos e tabelas de declarações com endereçamento |
| `sintatico.py` | Gramática, FIRST/FOLLOW, tabela preditiva, pilha e árvore sintática |
| `semantico.py` | Caminhamento da árvore, declaração, tipos, coerções e ações de tradução |
| `intermediario.py` | Temporários, rótulos, quádruplas e apresentação em TAC |
| `compilador.py` | Coordenação e bloqueio das etapas após erros |
| `main.py` | Leitura do arquivo, argumentos e saída de terminal |
| `tests/test_compilador.py` | Testes automatizados das regras e dos exemplos |

O próprio parser preditivo LL(1) cria a árvore: ao expandir uma produção, cria
os filhos e os associa às entradas da pilha; ao casar um terminal, guarda o
token no nó. Não existe um segundo parser para a fase semântica. A interface
`sintatico.analyze(tokens)` do Trabalho 2 continua disponível.

A **Tradução Dirigida pela Sintaxe (SDT)** ocorre no caminhamento dessa árvore.
Cada expressão sintetiza os atributos `type` (tipo) e `place` (nome, literal
ou temporário que contém seu valor). Os sufixos `E'` e `T'` recebem o valor
acumulado como atributo herdado, garantindo associatividade à esquerda:
`20 - 6 - 2` corresponde a `(20 - 6) - 2`. Os níveis `E`, `T` e `F` garantem
precedência e parênteses.

Na declaração, uma entrada válida recebe o offset atual, que avança pela
largura do tipo: `int = 4`, `float = 8`, `char = 1`. O offset começa em zero
em cada compilação, sem alinhamento adicional. A tabela semântica contém
somente variáveis declaradas; nomes de classe, método e temporários não
ocupam essa tabela. A tabela léxica original pode ser exibida com `--tokens`.

Conforme as regras do trabalho, há um único ambiente de declarações em
`main`, inclusive nos blocos de `if`/`else`: redeclarações são erros e todo uso
exige declaração anterior no caminhamento do fonte. Não são implementadas
regras adicionais de escopos aninhados ou de inicialização definitiva do Java.

Operações aritméticas e relacionais aceitam somente `int` e `float`.
Dois operandos inteiros produzem operação inteira, inclusive em divisão.
Se um operando for `float`, o inteiro é convertido por uma instrução separada
`tN = float(valor)`. Atribuições aceitam tipos iguais ou `float = int`;
estreitamento e incompatibilidades são erros. `char` permite atribuição de
literal ou variável `char`, mas não operações aritméticas ou relacionais.

Erros semânticos independentes são acumulados. Uma expressão já inválida
não causa um segundo erro de atribuição apenas por não ter um tipo válido.
O código intermediário fica em memória durante o caminhamento e é descartado
integralmente se houver qualquer erro semântico. Erros léxicos ou sintáticos
impedem o início da análise semântica.

Os temporários e rótulos reiniciam em `t1` e `L1` por compilação. Se o fonte
contiver uma variável como `t1`, esse nome é reservado e o gerador passa ao
próximo disponível para evitar colisão.

## Gramática e quádruplas

A gramática do Trabalho 2 permanece em `sintatico.py`, com a única adição
obrigatória `F -> char_lit`. FIRST, FOLLOW e tabela M são recalculados a partir
dela; eventuais conflitos LL(1) são detectados. `main` continua sendo `id`.

São aceitos tipos `int`/`float`/`char`, declarações sem inicialização,
atribuições, expressões `+`, `-`, `*`, `/`, e `if`/`if-else` com relações
`==`, `!=`, `<`, `>`. A assinatura não recebe argumentos. Recursos fora da
gramática, incluindo `while`, `<=`, `>=`, sinal unário e strings em expressões,
são rejeitados. O diferencial implementado é a representação em quádruplas.

Cada quádrupla é `(op, arg1, arg2, resultado)`. Por exemplo:

| TAC | OP | ARG1 | ARG2 | RESULTADO |
| --- | --- | --- | --- | --- |
| `t1 = a + 5` | + | a | 5 | t1 |
| `t4 = float(b)` | float | b | - | t4 |
| `resultado = t5` | = | t5 | - | resultado |
| `if False t3 goto L1` | if_false | t3 | - | L1 |
| `goto L2` | goto | - | - | L2 |
| `L1:` | label | - | - | L1 |

O traço representa um campo vazio. TAC e quádruplas representam a mesma
sequência de instruções. O projeto gera código intermediário; não executa
essas instruções nem produz bytecode Java.

## Verificação automatizada

```powershell
python -m unittest discover -s tests -v
```

Os testes verificam o TAC exato do Exemplo 1, offsets, os erros dos Exemplos 2
e 3, combinações de tipos, coerções, precedência, associatividade, `char`,
desvios aninhados, uso antes da declaração, colisões de temporários, bloqueio
de código em caso de erros e execução da interface de terminal.

## Roteiro sugerido para o vídeo (15 minutos)

1. **0–1 min:** apresentar os nomes da equipe e o objetivo do trabalho.
2. **1–3 min:** explicar o fluxo léxico, LL(1), árvore e SDT, apontando onde
   a árvore é criada em `sintatico.py`.
3. **3–6 min:** mostrar `semantico.py`: atributos `type/place`, declaração,
   larguras e offset, redeclaração, uso sem declaração e regras de coerção.
4. **6–8 min:** explicar temporários, precedência, rótulos e quádruplas em
   `intermediario.py`, incluindo o salto falso e o salto sobre o `else`.
5. **8–11 min:** executar o Exemplo 1 com `--quadruplas`; conferir a tabela
   (offsets 0, 4 e 8), as conversões e os rótulos no TAC.
6. **11–13 min:** executar os Exemplos 2 e 3; explicar cada erro e mostrar
   que ambos bloqueiam o TAC.
7. **13–15 min:** executar `Exemplo4_Char.java` e os testes; concluir a
   apresentação do código e dos resultados.

A entrega ainda exige gravar o vídeo de 10 a 20 minutos, publicá-lo no
YouTube e enviar o link no Classroom junto com o código-fonte.
