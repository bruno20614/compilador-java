"""SDT manual por caminhamento na árvore do parser LL(1).

Expressões sintetizam os atributos type/place. E' e T' recebem o resultado
acumulado (atributo herdado), preservando associatividade à esquerda.
As declarações atualizam o ambiente e o offset do único escopo de main.
"""

from dataclasses import dataclass

from intermediario import CodeGenerator, Quadruple
from sintatico import SyntaxNode
from symbol_table import SymbolTable
from token_model import Token, TokenType


@dataclass(frozen=True)
class SemanticError:
    token: Token
    message: str

    def __str__(self) -> str:
        return f"Linha {self.token.line}, coluna {self.token.column}: {self.message}"


@dataclass(frozen=True)
class Value:
    type: str
    place: str


@dataclass
class SemanticResult:
    symbols: SymbolTable
    errors: list[SemanticError]
    quadruples: list[Quadruple]

    @property
    def accepted(self) -> bool:
        return not self.errors

    @property
    def tac(self) -> list[str]:
        return [quad.to_tac() for quad in self.quadruples]


class SemanticAnalyzer:
    def __init__(self, tree: SyntaxNode):
        self.tree = tree
        self.symbols = SymbolTable()
        self.errors: list[SemanticError] = []
        reserved_names = set()
        pending = [tree]
        while pending:
            node = pending.pop()
            if node.token and node.token.token_type == TokenType.IDENTIFIER:
                reserved_names.add(node.token.lexeme)
            pending.extend(node.children)
        self.code = CodeGenerator(reserved_names)

    def analyze(self) -> SemanticResult:
        self._commands(self.tree.children[11])
        # Nenhum código, mesmo parcial, é publicado quando há erro semântico.
        quadruples = self.code.quadruples if not self.errors else []
        return SemanticResult(self.symbols, self.errors, quadruples)

    def _error(self, token: Token, message: str):
        self.errors.append(SemanticError(token, message))

    def _lookup(self, token: Token):
        symbol = self.symbols.get(token.lexeme)
        if symbol is None:
            self._error(token, f"Variável '{token.lexeme}' não declarada antes do uso.")
        return symbol

    def _commands(self, node: SyntaxNode):
        # CMDS é uma lista recursiva; a iteração evita recursão por comando.
        while node.children:
            command = node.children[0].children[0]
            if command.symbol == "DECL":
                self._declaration(command)
            elif command.symbol == "ATRIB":
                self._assignment(command)
            else:
                self._if_statement(command)
            node = node.children[1]

    def _declaration(self, node: SyntaxNode):
        type_name = node.children[0].children[0].token.lexeme
        token = node.children[1].token
        try:
            self.symbols.declare(token.lexeme, type_name)
        except ValueError as error:
            self._error(token, str(error))

    def _assignment(self, node: SyntaxNode):
        token = node.children[0].token
        target = self._lookup(token)
        value = self._expression(node.children[2])
        if target is None or value is None:
            return
        if target.type == "float" and value.type == "int":
            value = self._to_float(value)
        elif target.type != value.type:
            if target.type == "int" and value.type == "float":
                message = "Estreitamento inválido: int recebendo float"
            else:
                message = f"Atribuição incompatível: {target.type} recebendo {value.type}"
            self._error(token, f"{message} na variável '{token.lexeme}'.")
            return
        self.code.emit("=", value.place, result=token.lexeme)

    def _to_float(self, value: Value) -> Value:
        return Value("float", self.code.operation("float", value.place))

    def _binary(self, left: Value | None, operator: Token, right: Value | None):
        if any(value is not None and value.type == "char" for value in (left, right)):
            self._error(operator, f"Operação '{operator.lexeme}' com char não permitida; use int ou float.")
            return None
        if left is None or right is None:
            return None
        type_name = "float" if "float" in (left.type, right.type) else "int"
        if type_name == "float":
            if left.type == "int":
                left = self._to_float(left)
            if right.type == "int":
                right = self._to_float(right)
        place = self.code.operation(operator.lexeme, left.place, right.place)
        return Value(type_name, place)

    def _expression(self, node: SyntaxNode) -> Value | None:
        value = self._term(node.children[0])
        tail = node.children[1]
        while tail.children:
            operator = tail.children[0].token
            right = self._term(tail.children[1])
            value = self._binary(value, operator, right)
            tail = tail.children[2]
        return value

    def _term(self, node: SyntaxNode) -> Value | None:
        value = self._factor(node.children[0])
        tail = node.children[1]
        while tail.children:
            operator = tail.children[0].token
            right = self._factor(tail.children[1])
            value = self._binary(value, operator, right)
            tail = tail.children[2]
        return value

    def _factor(self, node: SyntaxNode) -> Value | None:
        first = node.children[0]
        if first.symbol == "(":
            return self._expression(node.children[1])
        token = first.token
        if first.symbol == "id":
            symbol = self._lookup(token)
            return Value(symbol.type, token.lexeme) if symbol else None
        type_name = {
            TokenType.INTEGER: "int", TokenType.FLOAT: "float", TokenType.CHAR: "char"
        }[token.token_type]
        return Value(type_name, token.lexeme)

    def _condition(self, node: SyntaxNode) -> Value | None:
        left = self._expression(node.children[0])
        operator = node.children[1].children[0].token
        right = self._expression(node.children[2])
        return self._binary(left, operator, right)

    def _if_statement(self, node: SyntaxNode):
        condition = self._condition(node.children[2])
        otherwise = node.children[7]
        false_label = self.code.label()
        end_label = self.code.label() if otherwise.children else false_label
        if condition is not None:
            self.code.emit("if_false", condition.place, result=false_label)
        self._commands(node.children[5])
        if otherwise.children:
            self.code.emit("goto", result=end_label)
        self.code.emit("label", result=false_label)
        if otherwise.children:
            self._commands(otherwise.children[2])
            self.code.emit("label", result=end_label)


def analyze(tree: SyntaxNode) -> SemanticResult:
    return SemanticAnalyzer(tree).analyze()
