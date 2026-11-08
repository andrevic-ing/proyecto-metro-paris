# -*- coding: utf-8 -*-
"""Pruebas de la Parte 1. Se corre con:  python pruebas_parte1.py"""
import heapq
import os
import random
import tempfile
import unittest

import escape_metro as em


def escribir_temp(texto):
    fd, ruta = tempfile.mkstemp(suffix='.txt')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(texto)
    return ruta


def cargar(texto):
    ruta = escribir_temp(texto)
    try:
        return em.leer_input(ruta)
    finally:
        os.remove(ruta)


BASE = """15 22
""" + "\n".join("%d %d" % (i, 1 + i % 3) for i in range(1, 16))


class PruebasHeap(unittest.TestCase):
    def test_contra_heapq(self):
        random.seed(1)
        for _ in range(200):
            h = em.MinHeap()
            ref = []
            for _ in range(random.randint(0, 60)):
                if ref and random.random() < 0.4:
                    self.assertEqual(h.pop(), heapq.heappop(ref))
                else:
                    x = (random.randint(0, 20), random.randint(0, 10 ** 6))
                    h.push(x)
                    heapq.heappush(ref, x)
            self.assertEqual(len(h), len(ref))
            while ref:
                self.assertEqual(h.pop(), heapq.heappop(ref))

    def test_vacio(self):
        with self.assertRaises(IndexError):
            em.MinHeap().pop()


class PruebasEjemplo(unittest.TestCase):
    def setUp(self):
        aqui = os.path.dirname(os.path.abspath(__file__))
        self.p = em.leer_input(os.path.join(aqui, 'input.txt'))

    def test_lectura(self):
        self.assertEqual(len(self.p.transbordo), 15)
        self.assertEqual(sum(len(v) for v in self.p.ady.values()), 22)
        self.assertEqual((self.p.origen_p, self.p.origen_a,
                          self.p.destino_p, self.p.destino_a), (1, 12, 7, 8))

    def test_tiempos(self):
        rp = em.camino_minimo(self.p, 1, 7)
        ra = em.camino_minimo(self.p, 12, 8)
        self.assertEqual(rp.duracion, 28)
        self.assertEqual(ra.duracion, 22)
        self.assertEqual([x.estacion for x in rp.pasos], [1, 2, 2, 5, 6, 7])

    def test_reporte_igual_al_enunciado(self):
        res, _ = em.resolver(self.p)
        txt = em.construir_reporte(res)
        for linea in ('Tiempo Total de la Operación: 28 minutos',
                      '* Amélie arranca en el minuto: 6 (Debe esperar 6 minutos en su estación de origen)',
                      'Minuto 7: Estación 2 (Termina Transbordo a L4)',
                      'Minuto 28: Estación 7 (Destino Compuerta D1)',
                      'Minuto 6: Estación 12 (Origen - Inicia Movimiento)',
                      'Minuto 28: Estación 8 (Destino Compuerta D2)',
                      'Resultado de Sincronización: ÉXITO. Llegada simultánea en el minuto 28.'):
            self.assertIn(linea, txt)


def mini(extra='', tuneles=None):
    """Grafo chico: 1 -L1-> 2 (4), transbordo en 2 = 3, 2 -L4-> 3 (8)."""
    tuneles = tuneles or ["1 2 4 L1", "2 3 8 L4"]
    return "3 %d\n1 1\n2 3\n3 1\n%s\n1 1 3 3\n%s\n" % (len(tuneles), "\n".join(tuneles), extra)


class PruebasReglas(unittest.TestCase):
    def test_transbordo_se_suma(self):
        p = cargar(mini())
        self.assertEqual(em.camino_minimo(p, 1, 3).llegada, 4 + 3 + 8)

    def test_misma_linea_no_cobra_transbordo(self):
        p = cargar(mini(tuneles=["1 2 4 L1", "2 3 8 L1"]))
        self.assertEqual(em.camino_minimo(p, 1, 3).llegada, 12)

    def test_retraso_duplica(self):
        p = cargar(mini("RETRASO L4"))
        self.assertEqual(em.camino_minimo(p, 1, 3).llegada, 4 + 3 + 16)

    def test_retraso_con_factor(self):
        p = cargar(mini("RETRASO L1 3"))
        self.assertEqual(em.camino_minimo(p, 1, 3).llegada, 12 + 3 + 8)

    def test_cierre_hace_esperar(self):
        # llega a 2 en el minuto 4; L4 cerrada de 0 a 10 -> transborda en 10
        p = cargar(mini("CIERRE L4 0 10"))
        r = em.camino_minimo(p, 1, 3)
        self.assertEqual(r.llegada, 10 + 3 + 8)
        self.assertIn(em.EV_ESPERA, [x.evento for x in r.pasos])

    def test_cierre_no_afecta_fuera_de_ventana(self):
        p = cargar(mini("CIERRE L4 20 30"))
        self.assertEqual(em.camino_minimo(p, 1, 3).llegada, 15)

    def test_cierre_total_sin_alternativa(self):
        p = cargar(mini("CIERRE L4"))
        self.assertIsNone(em.camino_minimo(p, 1, 3))

    def test_cierre_elige_alternativa(self):
        # camino corto con transbordo cerrado vs camino largo sin transbordo
        p = cargar(mini("CIERRE L4", tuneles=["1 2 4 L1", "2 3 8 L4", "1 3 50 L1"]))
        self.assertEqual(em.camino_minimo(p, 1, 3).llegada, 50)

    def test_salida_tardia_se_respeta(self):
        p = cargar(mini("CIERRE L4 0 10"))
        self.assertEqual(em.camino_minimo(p, 1, 3, t_inicio=20).llegada, 20 + 15)

    def test_origen_igual_destino(self):
        p = cargar(mini())
        r = em.camino_minimo(p, 2, 2)
        self.assertEqual(r.duracion, 0)

    def test_sin_camino(self):
        p = cargar(mini(tuneles=["1 2 4 L1"]))
        self.assertIsNone(em.camino_minimo(p, 1, 3))
        res, motivo = em.resolver(p)
        self.assertIsNone(res)
        self.assertIn('Pierre', motivo)
        self.assertIn('FALLO', em.construir_reporte(res, motivo))

    def test_sentido_de_los_arcos(self):
        p = cargar(mini())
        self.assertIsNone(em.camino_minimo(p, 3, 1))   # grafo dirigido


class PruebasParser(unittest.TestCase):
    def assertError(self, texto, fragmento=''):
        with self.assertRaises(em.ErrorDeEntrada) as cm:
            cargar(texto)
        self.assertIn(fragmento, str(cm.exception))

    def test_archivo_inexistente(self):
        with self.assertRaises(em.ErrorDeEntrada):
            em.leer_input('no_existe_123.txt')

    def test_comentarios_y_vacias(self):
        p = cargar("# hola\n\n" + mini() + "\n# fin\n")
        self.assertEqual(len(p.transbordo), 3)

    def test_estacion_repetida(self):
        self.assertError("2 0\n1 1\n1 2\n1 1 2 2\n", "repetida")

    def test_tunel_estacion_inexistente(self):
        self.assertError("2 1\n1 1\n2 1\n1 9 3 L1\n1 1 2 2\n", "no existe")

    def test_tiempo_negativo(self):
        self.assertError("2 1\n1 1\n2 1\n1 2 -3 L1\n1 1 2 2\n", "menor")

    def test_numero_invalido(self):
        self.assertError("2 1\n1 1\n2 1\n1 2 abc L1\n1 1 2 2\n", "entero")

    def test_falta_mision(self):
        self.assertError("2 1\n1 1\n2 1\n1 2 3 L1\n", "falta")

    def test_mision_con_estacion_inexistente(self):
        self.assertError("2 1\n1 1\n2 1\n1 2 3 L1\n1 1 2 99\n", "no existe")

    def test_directiva_desconocida_solo_avisa(self):
        p = cargar(mini("PATATA L1 3"))
        self.assertEqual(len(p.advertencias), 1)

    def test_bom_y_mayusculas(self):
        ruta = escribir_temp("﻿" + mini("cierre l4 1 2"))
        try:
            p = em.leer_input(ruta)
        finally:
            os.remove(ruta)
        self.assertEqual(p.cierres[0].linea, 'L4')


def referencia_bellman_ford(p, origen, destino, t0):
    """Método independiente: relaja TODO repetidamente hasta que nada mejore.
    No usa heap ni cola de prioridad."""
    mejor = {(origen, None): t0}
    cambio = True
    while cambio:
        cambio = False
        for (u, linea), t in list(mejor.items()):
            for tun in p.ady[u]:
                ts = t
                if linea is not None and linea != tun.linea:
                    ts = p.primer_instante_permitido(linea, tun.linea, t)
                    if ts == em.INFINITO:
                        continue
                    ts += p.transbordo[u]
                tl = ts + p.tiempo_tunel(tun)
                clave = (tun.destino, tun.linea)
                if tl < mejor.get(clave, em.INFINITO):
                    mejor[clave] = tl
                    cambio = True
    llegadas = [t for (s, _), t in mejor.items() if s == destino]
    return min(llegadas) if llegadas else None


class PruebasAleatorias(unittest.TestCase):
    def test_dijkstra_vs_referencia(self):
        random.seed(7)
        for caso in range(400):
            n = random.randint(2, 9)
            m = random.randint(0, 22)
            lineas = ['L1', 'L2', 'L3']
            filas = []
            for _ in range(m):
                filas.append("%d %d %d %s" % (random.randint(1, n), random.randint(1, n),
                                              random.randint(0, 9), random.choice(lineas)))
            extra = []
            for _ in range(random.randint(0, 2)):
                a = random.randint(0, 15)
                extra.append("CIERRE %s %d %d" % (random.choice(lineas), a, a + random.randint(1, 10)))
            if random.random() < 0.3:
                extra.append("RETRASO %s" % random.choice(lineas))
            txt = "%d %d\n%s\n%s\n1 1 %d %d\n%s\n" % (
                n, m, "\n".join("%d %d" % (i, random.randint(0, 5)) for i in range(1, n + 1)),
                "\n".join(filas), n, n, "\n".join(extra))
            p = cargar(txt)
            o, d = random.randint(1, n), random.randint(1, n)
            t0 = random.randint(0, 12)
            r = em.camino_minimo(p, o, d, t0)
            esperado = referencia_bellman_ford(p, o, d, t0)
            if esperado is None:
                self.assertIsNone(r, txt)
            else:
                self.assertEqual(r.llegada, esperado, txt)
                # la ruta devuelta debe ser coherente: minutos no decrecientes,
                # empieza en el origen y termina en el destino
                minutos = [x.minuto for x in r.pasos]
                self.assertEqual(minutos, sorted(minutos))
                self.assertEqual(r.pasos[0].estacion, o)
                self.assertEqual(r.pasos[-1].estacion, d)


if __name__ == '__main__':
    unittest.main(verbosity=1)
