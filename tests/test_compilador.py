import contextlib
import io
from pathlib import Path
import subprocess
import sys
import unittest

from compilador import compile_source
from lexer import Lexer
from sintatico import analyze, build_sets_and_table


ROOT = Path(__file__).resolve().parents[1]


def compile_body(body):
    return compile_source("public class Teste { public static void main() { " + body + " } }")


class CompilerTests(unittest.TestCase):
    def assert_rejected(self, result):
        self.assertFalse(result.accepted)
        self.assertEqual(result.tac, [])
        self.assertEqual(result.quadruples, [])

    def test_example_1_exact_tac_and_offsets(self):
        result = compile_source((ROOT / "exemplos/Exemplo1_SucessoTAC.java").read_text(encoding="utf-8"))
        self.assertTrue(result.accepted)
        self.assertEqual(result.tac, [
            "a = 10", "t1 = a + 5", "t2 = t1 * 2", "b = t2",
            "t3 = b > 20", "if False t3 goto L1", "t4 = float(b)",
            "t5 = t4 / 2.5", "resultado = t5", "goto L2", "L1:",
            "t6 = a - 1", "t7 = float(t6)", "resultado = t7", "L2:",
        ])
        self.assertEqual(
            [(s.lexeme, s.type, s.width, s.offset) for s in result.semantic.symbols.all_symbols()],
            [("a", "int", 4, 0), ("b", "int", 4, 4), ("resultado", "float", 8, 8)],
        )
        self.assertEqual(result.semantic.symbols.offset, 16)
        self.assertEqual(result.tac, [quad.to_tac() for quad in result.quadruples])

    def test_example_2_reports_both_errors(self):
        result = compile_source((ROOT / "exemplos/Exemplo2_ErroEscopo.java").read_text(encoding="utf-8"))
        self.assert_rejected(result)
        errors = result.semantic.errors
        self.assertEqual(len(errors), 2)
        self.assertIn("Redeclaração", str(errors[0]))
        self.assertIn("'b' não declarada", str(errors[1]))
        self.assertEqual((errors[0].token.line, errors[1].token.line), (4, 5))
        self.assertEqual(result.semantic.symbols.offset, 4)
        self.assertEqual(result.semantic.symbols.get("a").type, "int")

    def test_example_3_reports_both_type_errors(self):
        result = compile_source((ROOT / "exemplos/Exemplo3_ErroTipos.java").read_text(encoding="utf-8"))
        self.assert_rejected(result)
        self.assertEqual(len(result.semantic.errors), 2)
        self.assertIn("Estreitamento", str(result.semantic.errors[0]))
        self.assertIn("char recebendo int", str(result.semantic.errors[1]))

    def test_character_assignment_and_width(self):
        result = compile_body("char a; char b; int c; float d; a = 'z'; b = (a);")
        self.assertTrue(result.accepted)
        self.assertEqual(result.tac, ["a = 'z'", "b = a"])
        self.assertEqual([s.offset for s in result.semantic.symbols.all_symbols()], [0, 1, 2, 6])
        self.assertEqual(result.semantic.symbols.offset, 14)

    def test_character_escapes(self):
        for literal in [r"'\n'", r"'\''", r"'\\'"]:
            with self.subTest(literal=literal):
                result = compile_body(f"char a; a = {literal};")
                self.assertTrue(result.accepted)
                self.assertEqual(result.tac, [f"a = {literal}"])

    def test_all_numeric_and_assignment_type_combinations(self):
        for target in ("int", "float", "char"):
            for source_type, literal in [("int", "1"), ("float", "1.5"), ("char", "'a'")]:
                with self.subTest(target=target, source_type=source_type):
                    result = compile_body(f"{target} a; a = {literal};")
                    allowed = target == source_type or (target, source_type) == ("float", "int")
                    self.assertEqual(result.accepted, allowed)
                    if not allowed:
                        self.assert_rejected(result)

    def test_numeric_coercions_on_either_side(self):
        result = compile_body("float x; x = 1 + 2.5; x = 2.5 + 1;")
        self.assertTrue(result.accepted)
        self.assertEqual(result.tac, [
            "t1 = float(1)", "t2 = t1 + 2.5", "x = t2",
            "t3 = float(1)", "t4 = 2.5 + t3", "x = t4",
        ])

    def test_precedence_and_left_associativity(self):
        result = compile_body("int x; x = 20 - 6 - 2; x = 24 / 4 / 2; x = 2 + 3 * 4;")
        self.assertTrue(result.accepted)
        self.assertEqual(result.tac, [
            "t1 = 20 - 6", "t2 = t1 - 2", "x = t2",
            "t3 = 24 / 4", "t4 = t3 / 2", "x = t4",
            "t5 = 3 * 4", "t6 = 2 + t5", "x = t6",
        ])

    def test_character_is_forbidden_in_every_operator(self):
        for operator in ["+", "-", "*", "/", "==", "!=", "<", ">"]:
            with self.subTest(operator=operator):
                body = f"int x; x = 'a' {operator} 1;" if operator in "+-*/" else f"if ('a' {operator} 1) {{ }}"
                result = compile_body(body)
                self.assert_rejected(result)
                self.assertIn("com char", str(result.semantic.errors[0]))

    def test_relational_coercion_and_if_without_else(self):
        result = compile_body("int a; if (a < 2.5) { a = 1; }")
        self.assertTrue(result.accepted)
        self.assertEqual(result.tac, [
            "t1 = float(a)", "t2 = t1 < 2.5", "if False t2 goto L1", "a = 1", "L1:",
        ])

    def test_nested_conditionals_have_unique_defined_labels(self):
        result = compile_body("int a; if (a == 1) { if (a != 2) { a = 3; } else { a = 4; } } else { a = 5; }")
        self.assertTrue(result.accepted)
        labels = [q.result for q in result.quadruples if q.op == "label"]
        targets = [q.result for q in result.quadruples if q.op in {"goto", "if_false"}]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(set(labels), set(targets))
        self.assertEqual(len(labels), 4)

    def test_use_before_declaration_and_undeclared_target(self):
        result = compile_body("a = b + 1; int a; int b;")
        self.assert_rejected(result)
        self.assertEqual(len(result.semantic.errors), 2)

    def test_no_secondary_assignment_error_for_invalid_expression(self):
        result = compile_body("char a; a = missing + 1;")
        self.assert_rejected(result)
        self.assertEqual(len(result.semantic.errors), 1)

    def test_main_has_a_single_declaration_scope(self):
        result = compile_body("int a; if (1 < 2) { float a; char c; } char d;")
        self.assert_rejected(result)
        self.assertEqual(len(result.semantic.errors), 1)
        self.assertEqual([(s.lexeme, s.offset) for s in result.semantic.symbols.all_symbols()],
                         [("a", 0), ("c", 4), ("d", 5)])

    def test_temporaries_avoid_even_later_variable_names(self):
        result = compile_body("int a; a = 1 + 2; int t1; t1 = a * 2;")
        self.assertTrue(result.accepted)
        self.assertEqual(result.tac, ["t2 = 1 + 2", "a = t2", "t3 = a * 2", "t1 = t3"])

    def test_counters_reset_between_compilations(self):
        for _ in range(2):
            result = compile_body("int a; a = 1 + 2; if (a > 0) { }")
            self.assertEqual(result.tac[0], "t1 = 1 + 2")
            self.assertEqual(result.semantic.symbols.get("a").offset, 0)
            self.assertEqual(result.tac[-1], "L1:")

    def test_empty_main(self):
        result = compile_body("")
        self.assertTrue(result.accepted)
        self.assertEqual(result.tac, [])

    def test_lexical_errors_stop_pipeline(self):
        for source in ["int a; a = @;", "char a; a = '';", "char a; a = ''';", "char a; a = 'ab';", "/* unfinished"]:
            with self.subTest(source=source):
                result = compile_body(source)
                self.assert_rejected(result)
                self.assertTrue(result.lexical_errors)
                self.assertIsNone(result.semantic)

    def test_syntax_errors_stop_pipeline(self):
        for body in ["int a", "int a; a = (1 + );", "while (1 < 2) {}", "int a = 1;", 'char a; a = "a";', "if (1 <= 2) {}"]:
            with self.subTest(body=body):
                result = compile_body(body)
                self.assert_rejected(result)
                self.assertFalse(result.lexical_errors)
                self.assertTrue(result.syntax_errors)
                self.assertIsNone(result.semantic)

    def test_truncated_empty_or_extra_source(self):
        for source in ["", "public class A {", "public class A { public static void main() { } } extra"]:
            with self.subTest(source=source):
                result = compile_source(source)
                self.assert_rejected(result)
                self.assertTrue(result.syntax_errors)

    def test_small_buffers_do_not_change_compilation(self):
        source = (ROOT / "exemplos/Exemplo1_SucessoTAC.java").read_text(encoding="utf-8")
        self.assertEqual(compile_source(source, buffer_size=4).tac, compile_source(source).tac)

    def test_original_ll1_interface_and_character_first(self):
        first, _, table = build_sets_and_table()
        self.assertIn("char_lit", first["F"])
        self.assertEqual(table["F"]["char_lit"], ["char_lit"])
        tokens = Lexer("public class A { public static void main() { char a; a = 'a'; } }").analyze()
        self.assertEqual(analyze(tokens, show_report=False), (True, []))
        report = io.StringIO()
        with contextlib.redirect_stdout(report):
            self.assertTrue(analyze(tokens)[0])
        self.assertIn("TRACE:", report.getvalue())

    def test_cli_examples_and_exit_codes(self):
        for name, expected_code in [("Exemplo1_SucessoTAC.java", 0), ("Exemplo2_ErroEscopo.java", 1), ("Exemplo3_ErroTipos.java", 1)]:
            with self.subTest(name=name):
                completed = subprocess.run(
                    [sys.executable, str(ROOT / "main.py"), str(ROOT / "exemplos" / name), "--quadruplas"],
                    capture_output=True, text=True, encoding="utf-8", env=self._utf8_env(),
                )
                self.assertEqual(completed.returncode, expected_code, completed.stderr)
                self.assertIn("TABELA DE SÍMBOLOS ATUALIZADA", completed.stdout)
                self.assertEqual("CÓDIGO DE TRÊS ENDEREÇOS (TAC)" in completed.stdout, expected_code == 0)
                self.assertEqual(any(line.strip() == "QUÁDRUPLAS" for line in completed.stdout.splitlines()), expected_code == 0)

    @staticmethod
    def _utf8_env():
        import os
        return {**os.environ, "PYTHONIOENCODING": "utf-8"}


if __name__ == "__main__":
    unittest.main()
