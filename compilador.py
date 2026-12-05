"""Pipeline léxico -> LL(1)/árvore -> semântica/SDT -> TAC e quádruplas."""

from dataclasses import dataclass

from lexer import Lexer
from semantico import SemanticResult, analyze as analyze_semantics
from sintatico import parse
from symbol_table import SymbolTable
from token_model import Token, TokenType


@dataclass
class CompilationResult:
    tokens: list[Token]
    lexical_symbols: SymbolTable
    lexical_errors: list[Token]
    syntax_errors: list[str]
    buffer_snapshot: str = ""
    semantic: SemanticResult | None = None

    @property
    def accepted(self) -> bool:
        return not self.lexical_errors and not self.syntax_errors and self.semantic is not None and self.semantic.accepted

    @property
    def tac(self) -> list[str]:
        return self.semantic.tac if self.accepted else []

    @property
    def quadruples(self):
        return self.semantic.quadruples if self.accepted else []


def compile_source(source: str, buffer_size: int = 32, show_syntax: bool = False) -> CompilationResult:
    lexer = Lexer(source, buffer_size)
    tokens = lexer.analyze()
    lexical_errors = [token for token in tokens if token.token_type == TokenType.ERROR]
    result = CompilationResult(tokens, lexer.symbol_table, lexical_errors, [], lexer.reader.buffer_snapshot())
    if lexical_errors:
        return result
    syntax = parse(tokens, show_report=show_syntax)
    result.syntax_errors = syntax.errors
    if syntax.accepted:
        result.semantic = analyze_semantics(syntax.tree)
    return result
