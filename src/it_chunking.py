import os
import re

IT_KB_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "it_kb")


def chunk_article(path):
    """Ek KB article ko '##' sections me todta hai. Har section = ek chunk."""
    with open(path, encoding="utf-8") as f:
        text = f.read()

    first_line = text.splitlines()[0]                 # "# KB001: VPN not connecting"
    title = first_line.lstrip("# ").strip()            # "KB001: VPN not connecting"
    article_id = title.split(":")[0]                   # "KB001"
    applies = re.search(r"Applies to:.*", text)        # "Applies to: ..." wali line
    applies = applies.group(0) if applies else ""

    chunks = []
    sections = re.split(r"\n## ", text)[1:]            # pehla hissa sirf title hai
    for i, section in enumerate(sections):
        heading, _, body = section.partition("\n")
        chunks.append({
            "id": f"{article_id}-s{i}",
            "article_id": article_id,
            "title": title,
            "section": heading.strip(),
            # har chunk me title + applies bhi, taaki chunk akela bhi samajh aaye
            "content": f"{title}\n{applies}\nSection: {heading.strip()}\n{body.strip()}",
        })
    return chunks


def load_all_chunks():
    all_chunks = []
    for name in sorted(os.listdir(IT_KB_DIR)):
        if name.endswith(".md"):
            all_chunks.extend(chunk_article(os.path.join(IT_KB_DIR, name)))
    return all_chunks


if __name__ == "__main__":
    chunks = load_all_chunks()
    print("Total chunks:", len(chunks))
    for c in chunks[:3]:
        print("\n---", c["id"], "|", c["section"])
        print(c["content"][:250])