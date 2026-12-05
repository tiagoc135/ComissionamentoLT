"""Conjunto de ícones SVG (desenho próprio, 24×24) recoloríveis.

Ficam em código para não depender de arquivos externos no .exe.
Use {c} para a cor principal.
"""

_BASE = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
         'stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{d}</svg>')

_DESENHOS = {
    # sinalização
    "octogono_alerta": '<path d="M8 2h8l6 6v8l-6 6H8l-6-6V8z" fill="{c}" stroke="{c}"/>'
                       '<path d="M12 7v6" stroke="#fff"/><circle cx="12" cy="17" r="0.6" stroke="#fff"/>',
    "triangulo_alerta": '<path d="M12 2.5 22.5 21h-21z" fill="{c}" stroke="{c}"/>'
                        '<path d="M12 9v5" stroke="#fff"/><circle cx="12" cy="17.5" r="0.6" stroke="#fff"/>',
    "circulo_alerta": '<circle cx="12" cy="12" r="10" fill="{c}"/>'
                      '<path d="M12 7v6" stroke="#fff"/><circle cx="12" cy="16.5" r="0.6" stroke="#fff"/>',
    "circulo_check": '<circle cx="12" cy="12" r="10" fill="{c}"/><path d="m7.5 12.5 3 3 6-6.5" stroke="#fff"/>',
    "circulo_x": '<circle cx="12" cy="12" r="10" fill="{c}"/><path d="m8.5 8.5 7 7m0-7-7 7" stroke="#fff"/>',
    "circulo_tracejado": '<circle cx="12" cy="12" r="9.5" stroke-dasharray="3.5 2.6"/>',
    "circulo_cheio": '<circle cx="12" cy="12" r="9" fill="{c}"/>',
    "circulo_vazio": '<circle cx="12" cy="12" r="9"/>',
    "circulo_menos": '<circle cx="12" cy="12" r="10" fill="{c}"/><path d="M7.5 12h9" stroke="#fff"/>',
    "circulo_interrogacao": '<circle cx="12" cy="12" r="10" fill="{c}"/>'
                            '<path d="M9.3 9a2.8 2.8 0 0 1 5.4 1c0 1.8-2.7 2.3-2.7 3.8" stroke="#fff"/>'
                            '<circle cx="12" cy="17" r="0.6" stroke="#fff"/>',
    "relogio": '<circle cx="12" cy="12" r="10"/><path d="M12 6.5V12l3.5 2"/>',
    "bandeira": '<path d="M5 22V3" /><path d="M5 4h12l-2.5 4L17 12H5" fill="{c}"/>',
    "estrela": '<path d="m12 2.5 2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4l-5.9 3.1 1.2-6.5L2.5 9.4l6.6-.9z" fill="{c}"/>',
    "escudo_check": '<path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5z" fill="{c}"/>'
                    '<path d="m8.5 12 2.5 2.5 4.5-5" stroke="#fff"/>',
    "chave_inglesa": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.2L3 17.8 6.2 21l6.3-6.3a4 4 0 0 0 5.2-5.4l-2.4 2.4-2.6-.6-.6-2.6z"/>',
    "raio": '<path d="M13 2 4 14h7l-1 8 9-12h-7z" fill="{c}"/>',
    "alfinete": '<path d="M12 22s7-6.3 7-12a7 7 0 0 0-14 0c0 5.7 7 12 7 12z" fill="{c}"/>'
                '<circle cx="12" cy="10" r="2.5" stroke="#fff"/>',
    "quadrado": '<rect x="3.5" y="3.5" width="17" height="17" rx="3" fill="{c}"/>',
    "losango": '<path d="m12 2 10 10-10 10L2 12z" fill="{c}"/>',
    "hexagono": '<path d="m12 2 8.7 5v10L12 22l-8.7-5V7z" fill="{c}"/>',
    "olho_cortado": '<path d="M2 12s3.6-7 10-7c2 0 3.7.7 5.1 1.6M22 12s-3.6 7-10 7c-2 0-3.7-.7-5.1-1.6"/>'
                    '<path d="m3 3 18 18"/>',
    "torre": '<path d="M12 2 7 22M12 2l5 20M8.2 17h7.6M9.3 12h5.4M10.4 7h3.2M4 7h16M8.2 17l6.5-5M15.8 17l-6.5-5"/>',
    "cadeado": '<rect x="4.5" y="10.5" width="15" height="11" rx="2" fill="{c}"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>',
    "lupa": '<circle cx="10.5" cy="10.5" r="7"/><path d="m21 21-5.5-5.5"/>',
    "sino": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z" fill="{c}"/><path d="M10 21h4"/>',
    "arquivo": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
    "documento": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
                 '<path d="M14 2v6h6M8 13h8M8 17h8M8 9h2"/>',
    "video": '<rect x="2.5" y="5" width="14" height="14" rx="2"/><path d="m16.5 10 5-3v10l-5-3z" fill="{c}"/>',
    "imagem": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/>'
              '<path d="m21 15-5-5L5 21"/>',
    "calendario": '<rect x="3" y="4.5" width="18" height="17" rx="2"/><path d="M3 9.5h18M8 2.5v4M16 2.5v4"/>',
    "whatsapp": '<path d="M12 2.5a9.5 9.5 0 0 0-8.2 14.3L2.5 21.5l4.8-1.3A9.5 9.5 0 1 0 12 2.5z" '
                'fill="{c}" stroke="{c}"/><path d="M8.6 8.2c.4 2.9 2.6 5.6 5.9 6.8l1.3-1.3 2 1"'
                ' stroke="#fff" stroke-width="1.6"/>',
    "compartilhar": '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/>'
                    '<circle cx="18" cy="19" r="2.5"/><path d="m8.2 10.8 7.6-4.6M8.2 13.2l7.6 4.6"/>',
    "cadeado_aberto": '<rect x="4.5" y="10.5" width="15" height="11" rx="2" fill="{c}"/><path d="M8 10.5V7a4 4 0 0 1 7.7-1.5"/>',
    "usuario": '<circle cx="12" cy="8" r="4.5" fill="{c}"/><path d="M3.5 21.5a8.5 8.5 0 0 1 17 0z" fill="{c}"/>',
    "ajuda": '<circle cx="12" cy="12" r="10"/><path d="M9.2 9a3 3 0 1 1 4 2.8c-.8.4-1.2 1-1.2 1.9v.8"/><path d="M12 17.5v.5"/>',
    "clipe": '<path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/>',
}

NOMES_ICONES = {
    "octogono_alerta": "Octógono de alerta", "triangulo_alerta": "Triângulo de alerta",
    "circulo_alerta": "Círculo de alerta", "circulo_check": "Círculo com check",
    "circulo_x": "Círculo com X", "circulo_tracejado": "Círculo tracejado",
    "circulo_cheio": "Círculo cheio", "circulo_vazio": "Círculo vazio",
    "circulo_menos": "Círculo com traço", "circulo_interrogacao": "Interrogação",
    "relogio": "Relógio", "bandeira": "Bandeira", "estrela": "Estrela",
    "escudo_check": "Escudo com check", "chave_inglesa": "Chave inglesa", "raio": "Raio",
    "alfinete": "Marcador", "quadrado": "Quadrado", "losango": "Losango",
    "hexagono": "Hexágono", "olho_cortado": "Olho cortado", "torre": "Torre",
    "cadeado": "Cadeado", "lupa": "Lupa",
}


def svg(nome: str, cor: str = "#000000") -> bytes:
    desenho = _DESENHOS.get(nome, _DESENHOS["circulo_cheio"])
    return _BASE.replace("{d}", desenho).replace("{c}", cor).encode("utf-8")


def nomes() -> list[str]:
    return list(_DESENHOS.keys())
