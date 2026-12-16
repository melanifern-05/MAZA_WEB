import unittest
from pathlib import Path
from app import app, nav, products, categories


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_pages(self):
        for url in [*nav, '/lista']:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_products(self):
        self.assertEqual(len(products), len({p['id'] for p in products}))
        root = Path(app.root_path)
        for p in products:
            self.assertTrue(p['codigo'])
            if p['imagen']:
                self.assertTrue((root / p['imagen'].lstrip('/')).is_file())
            self.assertTrue((root / 'catalogos/archivos_pdf' / p['archivo']).is_file())

    def test_pagination(self):
        seen = set()
        for n in range(1, (len(products)+11)//12+1):
            html = self.client.get('/catalogo', query_string={'pagina': n}).text
            self.assertLessEqual(html.count('data-id='), 12)
            for p in products:
                if f'data-id="{p["id"]}"' in html:
                    seen.add(p['id'])
        self.assertEqual(len(seen),len(products))

    def test_filters(self):
        for category in categories:
            result = self.client.get('/catalogo', query_string={'categoria': category})
            self.assertIn('data-id=',result.text)
        query = dict(q='BUJIA denso k16-tr11', vehiculo='Toyota')
        self.assertIn('K16TR11', self.client.get('/catalogo',query_string=query).text)
        self.assertIn('No encontramos',self.client.get('/catalogo?q=zzzzzzz').text)


if __name__ == '__main__':
    unittest.main()
