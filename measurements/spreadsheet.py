def safe_text(value):
    """保留文字欄位，避免試算表將外部字串當成公式。"""
    if isinstance(value, str) and (
        value.startswith(('\t', '\r', '\n')) or value.lstrip().startswith(('=', '+', '-', '@'))
    ):
        return "'" + value
    return value
