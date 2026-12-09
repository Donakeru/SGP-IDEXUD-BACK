

def format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f}".replace(".", ",") + " KB"
    return f"{size_bytes / (1024 * 1024):.1f}".replace(".", ",") + " MB"


def truncate_filename(name: str, max_length: int) -> str:
    """Acota el nombre a ``max_length`` caracteres conservando la extensión.

    Si la extensión es demasiado larga para dejar espacio al nombre (más de la mitad
    del límite), no se conserva y se corta el nombre completo.
    """
    if len(name) <= max_length:
        return name

    dot = name.rfind(".")
    extension = name[dot:] if dot > 0 else ""
    if not extension or len(extension) > max_length // 2:
        return name[:max_length]

    return name[: max_length - len(extension)] + extension
