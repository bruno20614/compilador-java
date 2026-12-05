"""Representação única do código: quádruplas com renderização em TAC."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Quadruple:
    op: str
    arg1: str = ""
    arg2: str = ""
    result: str = ""

    def to_tac(self) -> str:
        if self.op == "=":
            return f"{self.result} = {self.arg1}"
        if self.op == "float":
            return f"{self.result} = float({self.arg1})"
        if self.op == "if_false":
            return f"if False {self.arg1} goto {self.result}"
        if self.op == "goto":
            return f"goto {self.result}"
        if self.op == "label":
            return f"{self.result}:"
        return f"{self.result} = {self.arg1} {self.op} {self.arg2}"


class CodeGenerator:
    def __init__(self, reserved_names: set[str]):
        self.quadruples: list[Quadruple] = []
        self.reserved_names = reserved_names
        self.temp_count = 0
        self.label_count = 0

    def temporary(self) -> str:
        # Um programa pode declarar uma variável chamada t1, inclusive mais adiante.
        while True:
            self.temp_count += 1
            name = f"t{self.temp_count}"
            if name not in self.reserved_names:
                return name

    def label(self) -> str:
        self.label_count += 1
        return f"L{self.label_count}"

    def emit(self, op: str, arg1: str = "", arg2: str = "", result: str = ""):
        self.quadruples.append(Quadruple(op, arg1, arg2, result))

    def operation(self, op: str, arg1: str, arg2: str = "") -> str:
        temporary = self.temporary()
        self.emit(op, arg1, arg2, temporary)
        return temporary
