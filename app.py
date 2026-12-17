import json
import math
import re
import unicodedata
from pathlib import Path

from flask import Flask, render_template, request, url_for

app = Flask(__name__)
products = json.loads((Path(app.root_path)/'data/productos.json').read_text(encoding='utf8'))
categories = {}
for p in products:
    if p['imagen']:
        categories.setdefault(p['categoria'], p['imagen'])
    else:
        categories.setdefault(p['categoria'], '')
    if not categories[p['categoria']]:
        categories[p['categoria']] = p['imagen']
nav = {'/':'Inicio','/catalogo':'Catálogo','/mayoristas':'Mayoristas',
       '/sucursales':'Sucursales','/contacto':'Contacto'}
branches = {
    'Cochabamba': ('72201855','Av. Blanco Galindo, rotonda Perú, Centro Comercial Supermall, primer piso, oficina 33.',
                   'QEUf4xNpKkkFQhqf7','15:00 a 19:00'),
    'Santa Cruz': ('71028190','Doble Vía La Guardia, entre avenida Cuarto Anillo y calle Jorochito, acera sur.',
                   'im6461uGEgevcZoe9','14:00 a 18:00')
}
app.jinja_env.globals.update(nav=nav, branches=branches, categories=categories,
                            product_ids=[p['id'] for p in products])


def normalize(text):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFD', text.lower()))


def search_text(p):
    return normalize(' '.join([p['codigo'],p['nombre'],p['categoria'],p['subcategoria'],
                               p['marca'],p['descripcion'],*p['vehiculos'],*p['caracteristicas']]))


index = [(p,search_text(p)) for p in products]


@app.get('/catalogo')
def catalogo():
    cat, car, sub, q = (request.args.get(k,'').strip() for k in ('categoria','vehiculo','tipo','q'))
    words = [normalize(w) for w in q.split()]
    group = [(p,t) for p,t in index if not cat or p['categoria']==cat]
    cars = sorted({m for p,_ in group for m in p['vehiculos']})
    types = sorted({p['subcategoria'] for p,_ in group if p['subcategoria']})
    found = [p for p,t in group if (not car or car in p['vehiculos'])
             and (not sub or p['subcategoria']==sub) and all(w in t for w in words)]
    pages = math.ceil(len(found)/12)
    num = max(1,min(request.args.get('pagina',1,type=int),pages))
    def link(n):
        return url_for('catalogo',categoria=cat,vehiculo=car,tipo=sub,q=q,pagina=n)
    return render_template('catalogo.html',cat=cat,car=car,sub=sub,q=q,cars=cars,types=types,
                           items=found[(num-1)*12:num*12],total=len(found),num=num,pages=pages,link=link)


@app.get('/lista')
def lista():
    return render_template('lista.html',items={p['id']:{k:p[k] for k in ('nombre','codigo','marca','imagen')}
                                               for p in products})


@app.get('/')
@app.get('/mayoristas')
@app.get('/sucursales')
@app.get('/contacto')
def page():
    return render_template((request.path[1:] or 'index')+'.html')


if __name__=='__main__':
    import http.client
    import sys
    import webbrowser
    from werkzeug.serving import make_server

    host, port = '127.0.0.1', 5050
    url = f'http://{host}:{port}/'
    connection = http.client.HTTPConnection(host, port, timeout=2)
    try:
        connection.request('GET', '/')
        active = b'Auto Repuestos MAZA Bolivia' in connection.getresponse().read()
        if not active:
            sys.exit('El puerto 5050 está ocupado por otra aplicación.')
    except ConnectionRefusedError:
        active = False
    finally:
        connection.close()

    server = None if active else make_server(host, port, app, threaded=True)
    print('MAZA disponible en', url, flush=True)
    if '--abrir' in sys.argv:
        webbrowser.open(url)
    if server:
        server.serve_forever()
