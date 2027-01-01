#!/usr/bin/env python3
"""Lee las tarifas de peaje que publica el MOP y actualiza peajes.json. Lo ejecuta GitHub solo (.github/workflows/peajes.yml).

Cada PDF se reconoce por su título. Un precio nuevo se acepta solo si es creíble; si no, se conserva el anterior y se deja un aviso.
Uso: actualizar_peajes.py [--probar]   --probar compara lo leído con la tabla, sin escribir nada."""
import datetime, hashlib, json, re, subprocess, sys, unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PAGINA = 'https://concesiones.mop.gob.cl/peajes-y-porticos/'
AQUI = Path(__file__).resolve().parent
# Título del PDF -> nombre o nombres de plaza: (precio normal, hora punta). Los números son la posición del precio
# entre todos los de las filas "Autos", de izquierda a derecha y de arriba abajo.
FUENTES = {
    'ACCESO IQUIQUE': {'Ruta 1, acceso a Iquique': (0,), 'Ruta 16, acceso a Iquique': (1,)},
    'REGION DE ANTOFAGASTA': {'Ruta 1, Antofagasta': (0,), 'Acceso aeropuerto Antofagasta': (1,), 'Ruta 5, Antofagasta': (2,)},
    'RUTAS DEL LOA': {'Rutas del Loa': (0,)},
    'VALLENAR - CALDERA': {'Puerto Viejo': (0,), 'Totoral': (1,)},
    'LA SERENA - VALLENAR': {'Cachiyuyo': (0,), 'Punta Colorada': (1,)},
    'RUTA 43': {'Ruta 43, La Serena - Ovalle': (0,)},
    'LOS VILOS - LA SERENA': {'Lateral Guanaqueros': (0,), 'Lateral Tongoy': (0,), 'Lateral Ovalle': (0,), 'Lateral Canela': (0,), 'Troncal Norte, Ruta 5': (1,), 'Puerto Oscuro': (1,)},
    'SANTIAGO - LOS VILOS': {'Pórtico La Montaña': (2, 6), 'Pórtico Lo Pinto': (3, 7), 'Lampa': (8,), 'Las Vegas, Llay Llay': (9,), 'Pichidangui': (10,), 'Túnel El Melón': (11,)},
    'NOGALES - PUCHUNCAVI': {'Nogales': (0, 1), 'Bypass Puchuncaví': (2, 3)},
    'RUTA 60 CH': {'Panquehue': (6, 7), 'Monasterio': (8, 9)},
    'RUTA 68': {'Lateral Troncal Sur': (0,), 'Troncal Sur': (0,), 'Lateral Ruta 68': (0,), 'Zapata': (1, 2), 'Lo Prado': (1, 2)},
    'LOS LIBERTADORES': {'Chacabuco': (0,), 'San Luis': (1,), 'San José': (1,), 'Lateral Colina': (1,), 'Las Canteras': (2,)},
    'LITORAL CENTRAL': {'Ruta F-90': (0, 1), 'Ruta F-962-G': (2,), 'Nuevo Camino Costero': (3,), 'Las Cruces': (4,)},
    'RUTA 66': {'Las Arañas, Ruta 66': (0,), 'San Pedro, Ruta 66': (1,)},
    'VARIANTE MELIPILLA': {'Variante Melipilla': (0,)},
    'SANTIAGO - TALCA': {'Angostura': (0,), 'Quinta': (0,), 'Lateral Ruta 5': (1,)},
    'TALCA - CHILLAN': {'Río Claro': (0,), 'Retiro': (0,), 'Lateral Ruta 5': (1,)},
    'CHILLAN - COLLIPULLI': {'Santa Clara': (0,), 'Las Maicas': (0,), 'Lateral Ruta 5': (1,)},
    'COLLIPULLI - TEMUCO': {'Lateral Ruta 5': (0,), 'Púa': (1,)},
    'TEMUCO - RIO BUENO': {'Lateral Ruta 5': (0,), 'Quepe': (1,), 'Lanco': (1,), 'La Unión': (1,)},
    'RIO BUENO - PUERTO MONTT': {'Lateral Ruta 5': (0,), 'Cuatro Vientos': (1,), 'Bypass Puerto Montt': (2,)},
    'PUERTO MONTT - PARGUA': {'Troncal Pargua': (0,), 'Trapén': (1,), 'Lateral Maullín': (2,), 'Lateral Calbuco': (3,)},
    'RUTA DEL ITATA': {'Agua Amarilla': (0,), 'Rafael': (1,), 'Nueva Aldea': (2,)},
    'CONCEPCION - CABRERO': {'Huinanco': (0,), 'Puentes Negros': (1,)},
    'RUTA INTERPORTUARIA': {'Interportuaria, Penco': (0, 1), 'Interportuaria, Talcahuano': (4, 5), 'Interportuaria, Alessandri': (8, 9)},
    'RUTA 160': {'Chivilingo': (0,), 'Pilpilco': (1,)},
    'RUTA NAHUELBUTA': {'Renaico': (0,), 'Coihue': (1,)},
}
# "Lateral Ruta 5" se repite en toda la ruta: cada tramo manda entre estas latitudes (sur positivo).
TRAMOS = {'SANTIAGO - TALCA': (33, 35.17), 'TALCA - CHILLAN': (35.17, 36.59), 'CHILLAN - COLLIPULLI': (36.59, 37.93),
          'COLLIPULLI - TEMUCO': (37.93, 38.77), 'TEMUCO - RIO BUENO': (38.77, 40.35), 'RIO BUENO - PUERTO MONTT': (40.35, 42)}
PRECIO = re.compile(r'\$\s*([\d.]+)(?:,\d+)?')
OTRA_FILA = re.compile(r'^\s*(Motos|Buses|Cami[oó]n|Camionetas|Veh[ií]culos|Maquinaria|Autocarro)')


def bajar(url):
    r = subprocess.run(['curl', '-sSfL', '-m', '60', '--retry', '2', '-A', 'TeLlevoPeajes/1.0', url], capture_output=True)
    if r.returncode: raise OSError(r.stderr.decode(errors='replace').strip()[:200])
    return r.stdout


def plano(t):
    t = unicodedata.normalize('NFD', t).encode('ascii', 'ignore').decode().upper().replace('|', ' ')
    return re.sub(r'\s+', ' ', t)


def leer(pdf):
    """(título, año, precios de autos, huella de los encabezados) de un PDF."""
    t = subprocess.run(['pdftotext', '-layout', '-', '-'], input=pdf, capture_output=True, check=True).stdout.decode(errors='replace')
    lineas = [l for l in t.split('\n') if l.strip()]
    titulo = plano(' '.join(lineas[:2])); a = re.search(r'TARIFAS (20\d\d)', titulo)
    precios, abierto = [], False
    for l in lineas:
        if re.match(r'^\s*Autos', l): abierto = True
        elif OTRA_FILA.match(l): abierto = False
        if abierto and PRECIO.search(l):
            precios += [int(x.replace('.', '')) for x in PRECIO.findall(l)]; abierto = False
    cabeza = re.sub(r'[^A-Z]', '', plano(t.split('$')[0]))
    return titulo, int(a[1]) if a else 0, precios, hashlib.sha256(cabeza.encode()).hexdigest()[:12]


def corresponde(nombre, titulo):
    return re.search(r'(?<![A-Z0-9])' + re.escape(nombre) + r'(?![A-Z0-9])', titulo) is not None


def revisar(tabla, huellas):
    """Aplica a `tabla` lo publicado. Devuelve (cambios, avisos, huellas nuevas, leídos)."""
    html = bajar(PAGINA).decode(errors='replace')
    urls = sorted(set(re.findall(r'https://concesiones\.mop\.gob\.cl/uploads/[^"\'<> ]+?/(?:20\d\d/\d\d)/[^"\'<> ]+\.pdf', html)))
    docs, avisos = [], []

    def uno(u):
        try: return (*leer(bajar(u)), u)
        except (OSError, subprocess.CalledProcessError): return None
    with ThreadPoolExecutor(4) as ex: docs = [d for d in ex.map(uno, urls) if d]
    if not docs: raise OSError('la página del MOP no tiene PDF legibles')
    cambios, nuevas, leidos = [], dict(huellas), {}
    for nombre, plazas in FUENTES.items():
        # Del mismo tramo, el año más nuevo y luego la publicación más reciente.
        d = max((d for d in docs if corresponde(nombre, d[0]) and d[1]), key=lambda d: (d[1], re.search(r'/(20\d\d/\d\d)/', d[4])[1]), default=None)
        if not d: avisos.append(f'{nombre}: no encontré su PDF'); continue
        _, anio, precios, huella, _ = d
        mismo = huellas.get(nombre) == huella; malo = []; copia = [dict(q) for q in tabla['plazas']]; previos = len(cambios)
        for n, pos in plazas.items():
            for q in tabla['plazas']:
                if q['n'] != n or (n == 'Lateral Ruta 5' and not TRAMOS[nombre][0] < float(q['id'].split('/')[0]) <= TRAMOS[nombre][1]): continue
                if max(pos) >= len(precios): malo.append(f'{n} sin precio legible'); continue
                leidos[q['id']] = [precios[i] for i in pos]
                if anio < q.get('a', tabla['anio']): continue
                for campo, i in zip(('p', 'pp'), pos):
                    viejo, nuevo = q.get(campo), precios[i]
                    if viejo == nuevo: continue
                    r = nuevo / viejo if viejo else 0
                    # Con los mismos encabezados se acepta una rebaja o alza grande. Si cambió el formato, solo un reajuste normal.
                    if not (.4 <= r <= 2 if mismo else .85 <= r <= 1.25): malo.append(f'{n} de ${viejo} a ${nuevo}'); continue
                    q[campo] = nuevo; cambios.append(f'{n}: ${viejo} a ${nuevo}')
                if not any(m.startswith(n + ' ') for m in malo): q['a'] = anio
        if malo and not mismo: tabla['plazas'] = copia; del cambios[previos:]  # formato nuevo y algo no calza: no se confía en nada
        if malo: avisos.append(f'{nombre}: ' + ', '.join(sorted(set(malo))))
        else: nuevas[nombre] = huella
    return cambios, avisos, nuevas, leidos


def main():
    ruta, est = AQUI / 'peajes.json', AQUI / 'estado.json'
    tabla = json.loads(ruta.read_text(encoding='utf-8'))
    estado = json.loads(est.read_text(encoding='utf-8')) if est.exists() else {'huellas': {}, 'fallas': 0, 'avisos': []}
    antes = json.dumps(tabla, sort_keys=True); hoy = datetime.date.today().isoformat(); aviso = ''
    try:
        cambios, avisos, huellas, leidos = revisar(tabla, estado['huellas'])
    except OSError as e:
        if '--probar' in sys.argv: raise
        estado['fallas'] += 1; print('No pude consultar al MOP:', e)
        if estado['fallas'] == 4: aviso = f'Van 4 revisiones seguidas sin poder leer {PAGINA}. La app sigue usando la última tabla.\n\nÚltimo error: {e}'
    else:
        if '--probar' in sys.argv:
            print(len(leidos), 'plazas leídas;', len([q for q in tabla['plazas'] if q['p'] is not None and q['id'] not in leidos]), 'con precio sin fuente')
            print('\n'.join(['Cambios:', *sorted(set(cambios)), 'Avisos:', *avisos])); return
        if avisos and avisos != estado['avisos']: aviso = f'No pude actualizar algunas tarifas de {PAGINA}. La app sigue usando las anteriores:\n\n' + '\n'.join('- ' + a for a in avisos)
        estado.update(huellas=huellas, avisos=avisos, fallas=0, revisado=hoy)
        if json.dumps(tabla, sort_keys=True) != antes:
            # La app compara fechas: siempre tiene que avanzar.
            tabla['fecha'] = max(hoy, (datetime.date.fromisoformat(tabla['fecha']) + datetime.timedelta(1)).isoformat())
            ruta.write_text(json.dumps(tabla, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        print('\n'.join(sorted(set(cambios))) or 'Sin cambios')
    estado['intento'] = hoy
    est.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    if aviso: (AQUI / 'aviso.md').write_text(aviso + '\n', encoding='utf-8')


if __name__ == '__main__': main()
