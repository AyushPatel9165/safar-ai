from core.rag import build_index


if __name__ == "__main__":
    try:
        print(f"Indexed {build_index()} guide chunks.")
    except Exception as exc:
        print(f"Skipped guide indexing during build: {exc}")
