"""Use the official EFRAG converter and require its structured validation verdict."""
import json
import runpy
import sys


if __name__ == "__main__":
    script, source, output, taxonomy = sys.argv[1:]
    converter = runpy.run_path(script)
    parse = converter["createArgParser"]()
    sys.argv = [script, source, output, "--offline", "--taxonomy-packages", taxonomy]
    arguments = converter["parseArgs"](parse)
    result, _ = converter["doConversion"](arguments)
    errors = [
        message.messageText for message in result.userMessages
        if str(message.severity).lower() == "error"
    ]
    print("EFRAG_RESULT=" + json.dumps(
        {"valid": result.isXbrlValid and not result.hasErrors(), "errors": errors},
        ensure_ascii=True,
    ))
