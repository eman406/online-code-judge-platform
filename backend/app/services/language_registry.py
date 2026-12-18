from dataclasses import dataclass

from app.models.submission import ProgrammingLanguage


@dataclass(frozen=True)
class LanguageSpec:
    language: ProgrammingLanguage
    display_name: str
    file_extension: str
    judge0_language_id: int
    is_compiled: bool
    default_starter_code: str


LANGUAGE_REGISTRY: dict[ProgrammingLanguage, LanguageSpec] = {
    ProgrammingLanguage.PYTHON: LanguageSpec(
        language=ProgrammingLanguage.PYTHON,
        display_name="Python 3",
        file_extension=".py",
        judge0_language_id=71,
        is_compiled=False,
        default_starter_code=(
            "import sys\n\n"
            "def solve():\n"
            "    data = sys.stdin.read().strip()\n"
            "    # Write your solution here\n\n"
            'if __name__ == "__main__":\n'
            "    solve()\n"
        ),
    ),
    ProgrammingLanguage.CPP: LanguageSpec(
        language=ProgrammingLanguage.CPP,
        display_name="C++ (GCC)",
        file_extension=".cpp",
        judge0_language_id=54,
        is_compiled=True,
        default_starter_code=(
            "#include <iostream>\n"
            "using namespace std;\n\n"
            "int main() {\n"
            "    ios::sync_with_stdio(false);\n"
            "    cin.tie(nullptr);\n"
            "    return 0;\n"
            "}\n"
        ),
    ),
    ProgrammingLanguage.JAVA: LanguageSpec(
        language=ProgrammingLanguage.JAVA,
        display_name="Java (OpenJDK)",
        file_extension=".java",
        judge0_language_id=62,
        is_compiled=True,
        default_starter_code=(
            "import java.util.*;\n\n"
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        Scanner sc = new Scanner(System.in);\n"
            "    }\n"
            "}\n"
        ),
    ),
    ProgrammingLanguage.JAVASCRIPT: LanguageSpec(
        language=ProgrammingLanguage.JAVASCRIPT,
        display_name="JavaScript (Node.js)",
        file_extension=".js",
        judge0_language_id=63,
        is_compiled=False,
        default_starter_code=(
            'const fs = require("fs");\n'
            'const input = fs.readFileSync(0, "utf8").trim();\n'
        ),
    ),
}


def get_language_spec(language: ProgrammingLanguage | str) -> LanguageSpec:
    lang_enum = (
        language
        if isinstance(language, ProgrammingLanguage)
        else ProgrammingLanguage(language)
    )
    return LANGUAGE_REGISTRY[lang_enum]


def list_supported_languages() -> list[dict[str, object]]:
    return [
        {
            "id": spec.language.value,
            "display_name": spec.display_name,
            "file_extension": spec.file_extension,
            "judge0_language_id": spec.judge0_language_id,
            "is_compiled": spec.is_compiled,
            "default_starter_code": spec.default_starter_code,
        }
        for spec in LANGUAGE_REGISTRY.values()
    ]
