"""Tests automatisés des règles de gestion. Lancer : python -m unittest discover tests -v"""
import os, sys, tempfile, unittest
os.environ["PHARMA_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import app as pharma  # noqa: E402

def client(user, pwd):
    c = pharma.app.test_client()
    assert c.post("/api/login", json={"username": user, "password": pwd}).status_code == 200
    return c

class PharmaTests(unittest.TestCase):
    def setUp(self):
        for t in ("sale_items", "sales", "stock_movements", "medicines", "customers", "suppliers", "users"):
            c = pharma.connect(); c.execute(f"DELETE FROM {t}"); c.close()
        c = pharma.connect(); pharma.seed(c); c.close()
        self.cash, self.pharm = client("caissiere", "caisse123"), client("pharmacien", "pharma123")
        self.store, self.mgr = client("magasinier", "stock123"), client("gerant", "gerant123")

    def stock(self, code):
        return next(m for m in self.pharm.get("/api/medicines?q=" + code).get_json()["items"])["stock"]
    def mid(self, code):
        return self.pharm.get("/api/medicines?q=" + code).get_json()["items"][0]["id"]

    def test_login_refuse(self):
        self.assertEqual(pharma.app.test_client().post("/api/login", json={"username": "x", "password": "y"}).status_code, 401)

    def test_roles(self):
        self.assertEqual(self.cash.post("/api/medicines", json={}).status_code, 403)
        self.assertEqual(self.cash.get("/api/users").status_code, 403)
        self.assertEqual(self.mgr.get("/api/users").status_code, 200)

    def test_ajout_et_recherche_medicament(self):
        r = self.pharm.post("/api/medicines", json={"code": "T001", "name": "Aspegic Test", "price": 900, "stock": 15, "min_stock": 5})
        self.assertEqual(r.status_code, 201)
        found = self.pharm.get("/api/medicines?q=aspegic").get_json()["items"]
        self.assertEqual((len(found), found[0]["stock"]), (1, 15))
        dup = self.pharm.post("/api/medicines", json={"code": "T001", "name": "Autre", "price": 1})
        self.assertEqual(dup.status_code, 400)

    def test_entree_stock(self):
        before = self.stock("MED001")
        r = self.store.post("/api/movements", json={"medicine_id": self.mid("MED001"), "type": "IN", "quantity": 30})
        self.assertEqual(r.status_code, 201); self.assertEqual(self.stock("MED001"), before + 30)

    def test_vente_met_a_jour_stock_et_monnaie(self):
        before = self.stock("MED001")
        r = self.cash.post("/api/sales", json={"items": [{"medicine_id": self.mid("MED001"), "quantity": 4}], "paid": 5000})
        self.assertEqual(r.status_code, 201)
        s = r.get_json()["sale"]; self.assertEqual((s["total"], s["change_given"]), (2000, 3000))
        self.assertEqual(self.stock("MED001"), before - 4)

    def test_vente_refusee_si_quantite_superieure_au_stock(self):
        before = self.stock("MED003")
        r = self.cash.post("/api/sales", json={"items": [{"medicine_id": self.mid("MED003"), "quantity": before + 1}]})
        self.assertEqual(r.status_code, 400); self.assertEqual(self.stock("MED003"), before)
        self.assertEqual(len(self.cash.get("/api/sales").get_json()["items"]), 0)

    def test_vente_atomique_une_ligne_invalide_annule_tout(self):
        a, b = self.stock("MED001"), self.stock("MED003")
        r = self.cash.post("/api/sales", json={"items": [{"medicine_id": self.mid("MED001"), "quantity": 2}, {"medicine_id": self.mid("MED003"), "quantity": b + 5}]})
        self.assertEqual(r.status_code, 400); self.assertEqual(self.stock("MED001"), a)

    def test_vente_refusee_perime_quantite_negative_paiement_insuffisant(self):
        for item, paid in [({"medicine_id": self.mid("MED009"), "quantity": 1}, None),
                           ({"medicine_id": self.mid("MED001"), "quantity": -3}, None),
                           ({"medicine_id": self.mid("MED001"), "quantity": 2}, 100)]:
            r = self.cash.post("/api/sales", json={"items": [item], "paid": paid})
            self.assertEqual(r.status_code, 400)

    def test_historique_et_indicateurs(self):
        self.cash.post("/api/sales", json={"items": [{"medicine_id": self.mid("MED002"), "quantity": 2}]})
        self.assertEqual(len(self.cash.get("/api/sales").get_json()["items"]), 1)
        d = self.mgr.get("/api/dashboard").get_json()
        self.assertEqual((d["sales_today"]["total"], d["expired_count"], d["out_count"]), (3000, 1, 1))
        rep = self.pharm.get("/api/reports?days=7").get_json(); self.assertEqual(rep["revenue"], 3000)

if __name__ == "__main__":
    unittest.main()
