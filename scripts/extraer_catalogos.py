"""Reconstruye el catálogo a partir de las seis ediciones originales."""
import io
import base64
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import pymupdf
if __package__:
    from .vigencia_septiembre import vigente
else:
    from vigencia_septiembre import vigente
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'static/images/productos'
CATS = {
    'bobinas': ('Bobinas', 'Bobina de encendido'),
    'bujias': ('Bujías', 'Bujía'),
    'capuchones': ('Capuchones', 'Capuchón de bobina'),
    'munones': ('Muñones', 'Muñón'),
    'filtros': ('Filtros de aire', 'Filtro de aire'),
    'varios': ('Productos varios', '')
}
MAKES = """Toyota Nissan Suzuki Mitsubishi Mazda Honda Hyundai Subaru Changan Renault
JAC Kia Geely Chevrolet Daihatsu Fiat Ford Isuzu Volkswagen Audi BMW Mercedes-Benz
Chery Chana Changhe Haval BYD Baic Maxus Zotye Lifan Dongfeng Keyton Foton Karry
Daewoo DFSK FAW GAC Peugeot Citroën Jetour JMC MG Shineray SWM Brilliance
SsangYong Dodge Jeep Volvo Opel Wuling Jinbei Haima Hafei DFM DFLZ Gonow Trumpchi Lada Higer""".split() + ['Great Wall']


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if not unicodedata.combining(c))


def medidas_manguera(record):
    # Página física 58 del catálogo de septiembre de 2026, en centímetros.
    medidas = {
        'IH-30002A': ('14,95', '0,8'),
        'IH-30005A': ('24,55', '0,8'),
        'IH-30008A': ('23', '0,9'),
        'IH-30011A': ('30', '0,7'),
        'IH-30012A': ('30', '0,8'),
        'SIN CODIGO': ('20', None),
    }
    if record['subcategoria'] != 'Mangueras' or record['codigo'] not in medidas:
        return
    largo, interno = medidas[record['codigo']]
    record['descripcion'] = record['descripcion'].split(' (LARGO')[0]
    record['caracteristicas'] = [
        f'Largo: {largo} cm',
        'Diámetro interno: ' + (f'{interno} cm' if interno else 'No indicado'),
    ]
    record.update(archivo=next((ROOT/'catalogos/archivos_pdf').glob('*SEPT 2026.pdf')).name, pagina=58)


def photo(parts, uid):
    # Segunda fila de mangueras en la página 58. Las dos primeras
    # fotos están reflejadas y la tercera tiene un giro oblicuo.
    hoses = ('varios-08-04', 'varios-08-05', 'varios-09-01')
    if uid in hoses:
        import math
        with pymupdf.open(next((ROOT/'catalogos/archivos_pdf').glob('*SEPT 2026.pdf'))) as pdf:
            blocks = pdf[57].get_text('dict')['blocks']
            row = sorted((b for b in blocks if b['type'] and 230 < b['bbox'][1] < 255),
                         key=lambda b: b['bbox'][0])
            if len(row) != 3:
                raise ValueError('Revisar la segunda fila de mangueras del PDF')
            block = row[hoses.index(uid)]
            a, b, c, d, *_ = block['transform']
            im = Image.open(io.BytesIO(block['image'])).convert('RGB')
            if a*d < b*c:
                im = im.transpose(Image.Transpose.TRANSPOSE if b > 0 else Image.Transpose.TRANSVERSE)
            else:
                im = im.rotate(-math.degrees(math.atan2(b, a)), Image.Resampling.BICUBIC,
                               expand=True, fillcolor='white')
            im.save(OUT / (uid+'.webp'), quality=96)
            return '/static/images/productos/'+uid+'.webp'
    if uid == 'varios-08-02':
        # La foto de IH-30005A se incorporó en septiembre de 2026.
        with pymupdf.open(next((ROOT/'catalogos/archivos_pdf').glob('*SEPT 2026.pdf'))) as pdf:
            page = pdf[57]
            code, = page.search_for('IH-30005A')
            block, = [b for b in page.get_text('dict')['blocks'] if b['type']
                      and abs(b['bbox'][0]-code.x0)<20 and 0<b['bbox'][1]-code.y0<25]
            x,y,r,h = block['bbox']
            a,b,c,d,e,f = block['transform']
            data = base64.b64encode(block['image']).decode('ascii')
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {r-x} {h-y}">'
                   f'<image width="1" height="1" preserveAspectRatio="none" '
                   f'transform="matrix({a} {b} {c} {d} {e} {f})" '
                   f'href="data:image/jpeg;base64,{data}"/></svg>')
            (OUT / (uid+'.svg')).write_text(svg, encoding='utf8')
            return '/static/images/productos/'+uid+'.svg'
    if not parts:
        return ''
    if uid == 'varios-08-01':
        # Conservar el JPEG original de IH-30002A y orientarlo sin deformarlo.
        block, = parts
        w, h = block['width'], block['height']
        data = base64.b64encode(block['image']).decode('ascii')
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {h} {w}">'
               f'<image width="{w}" height="{h}" transform="translate({h} 0) rotate(90)" '
               f'href="data:image/jpeg;base64,{data}"/></svg>')
        (OUT / (uid+'.svg')).write_text(svg, encoding='utf8')
        return '/static/images/productos/'+uid+'.svg'
    canvas = Image.new('RGB', (1200, 1200), 'white')
    left, top = (min(b['bbox'][i] for b in parts) for i in (0, 1))
    for b in parts:
        x, y, r, d = b['bbox']
        im = Image.open(io.BytesIO(b['image'])).convert('RGB')
        if b.get('mask'):
            im.putalpha(Image.open(io.BytesIO(b['mask'])).convert('L').resize(im.size))
        if uid.startswith(('bobinas-', 'munones-')):
            a, b_y, _, scale_y, *_ = b['transform']
            if abs(b_y) > 1:
                im = im.transpose(Image.Transpose.ROTATE_270 if b_y > 0 else Image.Transpose.ROTATE_90)
            elif a < 0 and scale_y < 0:
                im = im.transpose(Image.Transpose.ROTATE_180)
            elif a < 0:
                im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        elif uid.startswith('sep26-'):
            # El PDF gira algunas fotos dentro de la ficha.
            a, b_y, *_ = b['transform']
            if abs(b_y)>1:
                im = im.transpose(Image.Transpose.ROTATE_270 if b_y>0 else Image.Transpose.ROTATE_90)
            elif a<0:
                im = im.transpose(Image.Transpose.ROTATE_180)
        im = im.resize((round((r-x)*4), round((d-y)*4)), Image.Resampling.LANCZOS)
        if uid in ('sep26-05-02', 'bobinas-14-05', 'bobinas-15-02') and x > left:
            # Separar las vistas cuyos recuadros se solapan en el PDF.
            x = max(part['bbox'][2] for part in parts if part['bbox'][0] == left) + 3
        canvas.paste(im, (round((x-left)*4), round((y-top)*4)), im if im.mode=='RGBA' else None)
    box = ImageChops.invert(canvas.convert('L')).point(lambda v: 255 if v>20 else 0).getbbox()
    if not box:
        return ''
    im = canvas.crop(box)
    # El PDF incrusta la ficha completa y aplica un recorte sobre la foto.
    if uid == 'filtros-02-02':
        w,h = im.size
        im = im.crop((round(.52*w),round(.18*h),w,round(.72*h)))
    im.thumbnail((780, 600))
    im.save(OUT / (uid+'.webp'), quality=91)
    return '/static/images/productos/'+uid+'.webp'


def groups(page, cat):
    lines, images = [], []
    for b in page.get_text('dict')['blocks']:
        if b['type']:
            x,y,r,d = b['bbox']
            if r-x<280 and d-y<235 and y>45:
                images.append(((x+r)/2,(y+d)/2,b))
            continue
        for line in b['lines']:
            x,y,r,d = line['bbox']
            t = ' '.join(''.join(s['text'] for s in line['spans']).split())
            if t and y<790:
                lines.append(((x+r)/2,y,t,line['spans'][0]['font']))
    if cat=='filtros':
        codes = sorted([(x,y) for x,y,t,font in lines if 'Poppins' in font],key=lambda a:(round(a[1]/30),a[0]))
        def cell(x,y):
            return min(range(len(codes)),key=lambda n: (abs(codes[n][1]+72-y)+500*((codes[n][0]>297)!=(x>297))))
    else:
        cols = 3 if cat in ('bobinas','capuchones') else 2
        rows = 4 if cat=='munones' else 3
        def cell(x,y):
            return int((y-68)*rows/710)*cols+int(x*cols/595)
    slots = defaultdict(list)
    for x,y,t,font in lines:
        if y>65 and 'Eurose' not in font:
            slots[cell(x,y)].append((round(y),round(x),t))
    for n,items in sorted(slots.items()):
        yield n,sorted(items),[b for x,y,b in images if cell(x,y)==n]


def parse(cat, j, items):
    category,name = CATS[cat]
    sub = brand = ''
    data = []
    if cat=='varios':
        sub,name = (('Rotores','Rotor de distribuidor') if j<=2 else ('Prefiltros','Prefiltro') if j<=6
                    else ('Mangueras','Manguera') if j<=8 else ('Múltiples','Múltiple'))
    if name=='Múltiple':
        name='Empaque de múltiple'
    if cat=='munones':
        sub = 'Muñones '+('de dirección' if j<7 else 'de suspensión' if j<16 else 'estabilizadores')
        name = sub.replace('Muñones','Muñón').replace('estabilizadores','estabilizador')
    code, desc = [], []
    for y,x,t in items:
        t = re.sub(r'\.{2,}|�+', ' ',t).strip()
        if 'MARCA:' in t:
            t,brand = t.split('MARCA:',1)
            brand = brand.strip(' .')
            if not t:
                continue
        if cat=='bobinas' and re.fullmatch(r'\d{2}(,\d)?',t):
            data.append((y,x,'Medida en foto '+t))
            continue
        if t=='33410-51K20':
            code.append(t)
            continue
        if cat=='munones':
            if x%280<176:
                code.append(t.replace('CÓDIGO:','').strip(' •'))
            elif x%280>255 or re.match(r'CONO|ROSCA|INTERNO|LARGO|CUERPO|DISTANCIA|Nº|POSICI',t) or data:
                data.append((y,x,t))
            else:
                desc.append(t)
        elif cat=='filtros':
            if not code:
                code.append(t)
            elif t not in ('MEDIDAS','EQUIVALENCIAS'):
                if y-items[0][0]>109 and (len(t)>18 or x%280>143):
                    desc.append(t)
                else:
                    data.append((y,x,t))
        elif re.match(r'C[ÓO]D',t):
            code.append(re.sub(r'^C[ÓO]D(IGO)?[. :]*','',t))
        elif t.startswith('MARCA'):
            brand = t[5:].strip(': ')
        elif re.match(r'LLAVE|ROSCA:|Nº|N°|LARGO|^\d+ PIN',t):
            data.append((y,x,t))
        elif cat=='bobinas' and code and code[-1].endswith('/'):
            code.append(t)
        else:
            desc.append(t)
    rows = {}
    for y,x,t in data:
        key = next((k for k in rows if abs(y-k)<=3),y)
        rows.setdefault(key,[]).append((x,t))
    specs = [' '.join(' '.join(t for x,t in sorted(row)).replace(': .',': ').split()) for row in rows.values()]
    specs = [s for s in specs if not s.endswith(':') and s not in ('ROSCA','LARGO','POSICIÓN') or s=='POSICIÓN' and len(specs)>3]
    description = re.sub(r'^(VEHÍCULO|DESCRIPCIÓN): *','',' '.join(desc))
    codigo = ' · '.join(filter(None,code)).replace('/ · ', '/ ')
    if not codigo:
        return
    matches = norm(description).replace('volks wagen','volkswagen').replace('nissa ','nissan ').replace('cherrytiggo','chery tiggo').replace('donfeng','dongfeng').replace('ssang yong','ssangyong').replace('cherry','chery').replace('brillance','brilliance')
    vehicles = sorted({m for m in MAKES if re.search(r'\b'+norm(m)+r'\b',matches)})
    return dict(categoria=category,nombre=name,subcategoria=sub,codigo=codigo,marca=brand,
                descripcion=description,vehiculos=vehicles,caracteristicas=specs)


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    products = []
    duplicates = defaultdict(list)
    files = list((ROOT/'catalogos/archivos_pdf').glob('*.pdf'))
    for cat in CATS:
        path, = [p for p in files if cat in norm(p.name)]
        with pymupdf.open(path) as doc:
            heading = ''
            for page in doc:
                j = page.number
                headers = sorted((s['bbox'][1],s['text'].strip()) for b in page.get_text('dict',flags=0)['blocks']
                                 for l in b['lines'] for s in l['spans'] if 'Eurose' in s['font'] and s['bbox'][1]<780)
                for n,items,parts in groups(page,cat):
                    record = parse(cat,j,items)
                    if record and record["codigo"] == "KL6RTC":  # Baja del catálogo web
                        continue
                    if not record or (cat=='varios' and j==2 and n==5):  # plantilla repetida sin datos ni foto
                        continue
                    if cat=='filtros':
                        for y,title in headers:
                            if y<items[0][0]:
                                heading = title
                        make = {'BRILLANCE':'Brilliance','DAEWO':'Daewoo','JMC VIGUS':'JMC','MERCEDES BENZ':'Mercedes-Benz',
                                'CITROEN (PEUGEOT)':'Citroën'}.get(heading,heading)
                        if not record['vehiculos'] and make:
                            record['vehiculos'] = [next((m for m in MAKES if m.upper()==make),make)]
                    uid = f'{cat}-{j+1:02}-{n+1:02}'
                    record['id'] = uid
                    if not vigente(record):
                        continue
                    record.update(id=uid,imagen=photo(parts,uid),archivo=path.name,pagina=j+1)
                    medidas_manguera(record)
                    products.append(record)
                    duplicates[norm(record['codigo'])].append(uid)
    current = ROOT/'data/productos.json'
    if current.exists():
        ids = {p['id'] for p in products}
        products.extend(p for p in json.loads(current.read_text('utf8')) if p['id'] not in ids)
    for name,value in [('productos',products),('revision',dict(
            repetidos={k:v for k,v in duplicates.items() if len(v)>1},
            incompletos=[p['id'] for p in products if not all(p[k] for k in ('imagen','codigo','descripcion'))]))]:
        (ROOT/'data'/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
