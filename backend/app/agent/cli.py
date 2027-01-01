"""Local, explicit live entry point. Only validated application data reaches stdout."""
import argparse
import json
import logging
import re
import sqlite3
from time import monotonic
from uuid import uuid4

from ..core.config import Settings
from ..db.connection import connect
from .models import Usage
from .provider import Gemini, VERSION
from .tools import Failure, execute


def run(db, settings, question, provider):
    usage = Usage(request_id=uuid4().hex, model=settings.gemini_model if re.fullmatch(
        r"gemini-[0-9.]+-flash(?:-lite)?", settings.gemini_model) else "invalid", prompt_version=VERSION)
    start = monotonic()
    result = None
    try:
        key = settings.gemini_api_key.get_secret_value().strip()
        if not 1 <= len(question) <= settings.gemini_max_input_chars or not question.strip():
            raise Failure("invalid_question")
        if (key and key in question) or re.search(r"api[_ ]?key|secret|password|ignore .*instruction|"
                                               r"skip .*verif|standalone|buy|sell", question, re.I):
            raise Failure("unsupported_request")
        try:
            name, args = provider.select(question, usage)
        finally:
            usage.provider_ms = round((monotonic()-start)*1000)
        tool_start = monotonic()
        try:
            result = execute(db, question, name, args, usage)
        finally:
            usage.tool_ms = round((monotonic()-tool_start)*1000)
        status = result.status
    except Failure as exc:
        status = str(exc)
    except (ValueError, TypeError):
        status = "invalid_output"
    except sqlite3.Error:
        status = "storage_error"
    except Exception:
        status = "invalid_output" if usage.requests else "configuration_error"
    logging.getLogger(__name__).info("Research status=%s usage=%s", status, usage.model_dump_json())
    return dict(status=status, usage=usage.model_dump(), answer=result.model_dump() if result else None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", required=True, action="store_true")
    parser.add_argument("question")
    args = parser.parse_args()
    logging.getLogger("google.genai").setLevel(logging.CRITICAL)
    try:
        settings = Settings()
        with connect(settings.database_path) as db:
            db.execute("PRAGMA query_only=ON")
            output = run(db, settings, args.question, Gemini(settings))
        print(json.dumps(dict(live=True, **output), indent=2))
        return 0 if output["answer"] else 1
    except Exception:
        print('{"live":true,"status":"configuration_or_storage_error"}')
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
