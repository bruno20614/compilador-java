# Equipe: Bruno Costa Diniz Leandro e Joao Victor Silva Franca
"""Interface de terminal do compilador manual dos Trabalhos 1, 2 e 3."""

import argparse
from pathlib import Path

from compilador import compile_source
from lexer import Lexer
from token_model import TokenType


def print_header(title: str):
    print("\n" + "=" * 78)
    print(title.center(78))
    print("=" * 78)


def format_attribute(value):
    return "-" if value is None else str(value).replace("\n", "\\n").replace("\t", "\\t")


def print_tokens(tokens):
    print_header("LISTA / TABELA DE TOKENS")
    print(f"{'#':<5}{'LIN':<6}{'COL':<6}{'TIPO':<26}{'LEXEMA':<24}ATRIBUTO")
    for index, token in enumerate(tokens, 1):
        if token.token_type != TokenType.EOF:
            print(f"{index:<5}{token.line:<6}{token.column:<6}{token.type_name():<26}"
                  f"{token.lexeme!r:<24}{format_attribute(token.attribute)}")


def print_symbol_table(symbol_table, lexical=False):
    print_header("TABELA DE SÍMBOLOS LÉXICA" if lexical else "TABELA DE SÍMBOLOS ATUALIZADA")
    if lexical:
        print(f"{'ID':<8}{'LEXEMA':<30}OCORRÊNCIAS")
        for symbol in symbol_table.all_symbols():
            print(f"{symbol.symbol_id:<8}{symbol.lexeme:<30}{symbol.occurrences}")
    else:
        print(f"{'LEXEMA':<30}{'TYPE':<12}{'WIDTH (bytes)':<16}OFFSET")
        for symbol in symbol_table.all_symbols():
            print(f"{symbol.lexeme:<30}{symbol.type:<12}{symbol.width:<16}{symbol.offset}")
        print(f"Memória total (offset final): {symbol_table.offset} bytes")


def print_errors(tokens):
    errors = [token for token in tokens if token.token_type == TokenType.ERROR]
    print_header("ANÁLISE LÉXICA")
    if not errors:
        print("Aprovado: nenhum erro léxico encontrado.")
    for error in errors:
        print(f"Linha {error.line}, coluna {error.column}: {error.attribute} (lexema {error.lexeme!r})")


def parse_args():
    parser = argparse.ArgumentParser(description="Compilador manual: léxico, sintático LL(1), semântico e TAC.")
    parser.add_argument("arquivo", help="Arquivo-fonte com extensão .java")
    parser.add_argument("--buffer-size", type=int, default=32, help="Tamanho de cada buffer, mínimo 4 (padrão: 32)")
    parser.add_argument("--buffer-view", action="store_true", help="Mostra o estado final dos dois buffers")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--lexico", action="store_true", help="Executa somente o Trabalho 1")
    modes.add_argument("--sintatico", action="store_true", help="Exibe também FIRST/FOLLOW, tabela M e trace LL(1)")
    parser.add_argument("--tokens", action="store_true", help="Exibe a lista de tokens e a tabela léxica")
    parser.add_argument("--quadruplas", action="store_true", help="Exibe também o código intermediário em quádruplas")
    args = parser.parse_args()
    if args.buffer_size < 4:
        parser.error("--buffer-size deve ser pelo menos 4")
    return args


def main() -> int:
    args = parse_args()
    path = Path(args.arquivo)
    if path.suffix.lower() != ".java":
        raise SystemExit("Erro: o arquivo deve possuir extensão .java.")
    try:
        source = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise SystemExit(f"Erro ao ler {path}: {error}") from error

    print(f"Arquivo: {path}")
    if args.lexico:
        lexer = Lexer(source, args.buffer_size)
        tokens = lexer.analyze()
        print_tokens(tokens)
        print_symbol_table(lexer.symbol_table, lexical=True)
        print_errors(tokens)
        if args.buffer_view:
            print_header("ESTADO FINAL DOS DOIS BUFFERS")
            print(lexer.reader.buffer_snapshot())
        return int(any(token.token_type == TokenType.ERROR for token in tokens))

    result = compile_source(source, args.buffer_size, show_syntax=args.sintatico)
    print_errors(result.tokens)
    if args.tokens:
        print_tokens(result.tokens)
        print_symbol_table(result.lexical_symbols, lexical=True)
    if result.lexical_errors:
        print("Análises sintática e semântica não executadas: corrija os erros léxicos.")
    else:
        print_header("VEREDITO DA ANÁLISE SINTÁTICA LL(1)")
        if result.syntax_errors:
            print("Reprovado: programa sintaticamente inválido.")
            for error in result.syntax_errors:
                print(f"- {error}")
            print("Análise semântica não executada: corrija os erros sintáticos.")
        else:
            print("Aprovado: programa sintaticamente válido.")

    if result.semantic is not None:
        print_symbol_table(result.semantic.symbols)
        print_header("VEREDITO DA ANÁLISE SEMÂNTICA")
        if result.semantic.accepted:
            print("Aprovado: programa semanticamente válido.")
        else:
            print("Reprovado: programa semanticamente inválido.")
            for error in result.semantic.errors:
                print(f"- {error}")

    if result.accepted:
        print_header("CÓDIGO DE TRÊS ENDEREÇOS (TAC)")
        print("\n".join(result.tac) if result.tac else "(Programa sem instruções executáveis.)")
        if args.quadruplas:
            print_header("QUÁDRUPLAS")
            print(f"{'#':<5}{'OP':<14}{'ARG1':<24}{'ARG2':<24}RESULTADO")
            for index, quad in enumerate(result.quadruples, 1):
                print(f"{index:<5}{quad.op:<14}{quad.arg1 or '-':<24}"
                      f"{quad.arg2 or '-':<24}{quad.result or '-'}")
    else:
        print("\nTAC e quádruplas não gerados: o programa contém erros.")
    if args.buffer_view:
        print_header("ESTADO FINAL DOS DOIS BUFFERS")
        print(result.buffer_snapshot)
    return 0 if result.accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
