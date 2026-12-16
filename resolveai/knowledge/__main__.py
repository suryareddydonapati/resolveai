import argparse
from pathlib import Path

from resolveai.knowledge.embeddings import MODEL, MODEL_FINGERPRINT, encoder, import_model, verify_model
from resolveai.knowledge.index import Knowledge


def main():
    parser = argparse.ArgumentParser(description="Manage the local synthetic policy index")
    parser.add_argument("command", choices=("build", "verify-model", "import-model"))
    parser.add_argument("--source", type=Path)
    parser.add_argument("--device", choices=("auto", "mps", "cpu"), default="auto")
    args = parser.parse_args()
    knowledge = Knowledge(device=args.device)
    if args.command == "import-model":
        if args.source is None:
            parser.error("import-model requires --source")
        import_model(args.source, knowledge.model)
        print({"model": MODEL["model"], "verified_files": len(MODEL["sha256"])})
    elif args.command == "build":
        print(knowledge.build())
    else:
        verify_model(knowledge.model)
        model = encoder(knowledge.model, args.device)
        vector = model.encode(["synthetic policy verification"])[0]
        print({"model": MODEL["model"], "manifest_sha256": MODEL_FINGERPRINT,
               "device": model.device, "dimensions": len(vector), "verified_files": len(MODEL["sha256"])})


if __name__ == "__main__":
    main()
