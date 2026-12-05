from dataclasses import dataclass
from typing import Dict, List


@dataclass
class Symbol:
    symbol_id: int
    lexeme: str
    occurrences: int = 1
    type: str | None = None
    width: int | None = None
    offset: int | None = None


WIDTHS = {"int": 4, "float": 8, "char": 1}


class SymbolTable:
    def __init__(self) -> None:
        self._symbols: Dict[str, Symbol] = {}
        self._next_id = 0
        self.offset = 0

    def declare(self, lexeme: str, type_name: str) -> Symbol:
        """Insere somente declarações válidas, sem avançar offset em duplicatas."""
        if lexeme in self._symbols:
            raise ValueError(f"Redeclaração da variável '{lexeme}'.")
        width = WIDTHS[type_name]
        self.add(lexeme)
        symbol = self._symbols[lexeme]
        symbol.type = type_name
        symbol.width = width
        symbol.offset = self.offset
        self.offset += width
        return symbol

    def add(self, lexeme: str) -> int:
        if lexeme in self._symbols:
            self._symbols[lexeme].occurrences += 1
            return self._symbols[lexeme].symbol_id

        symbol = Symbol(
            symbol_id=self._next_id,
            lexeme=lexeme,
            occurrences=1,
        )

        self._symbols[lexeme] = symbol

        self._next_id += 1

        return symbol.symbol_id

    def get(self, lexeme: str):
        return self._symbols.get(lexeme)

    def all_symbols(self) -> List[Symbol]:
        return sorted(
            self._symbols.values(),
            key=lambda symbol: symbol.symbol_id
        )

    def __len__(self) -> int:
        return len(self._symbols)
