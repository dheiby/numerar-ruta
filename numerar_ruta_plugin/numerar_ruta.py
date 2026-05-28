# -*- coding: utf-8 -*-
# *****************************************************************************
#  Numerar Ruta - QGIS Plugin
#  Copyright (C) 2026 Dheiby Paz <ing.dheiby.paz@gmail.com>
#
#  This program is free software: you can redistribute it and/or modify it
#  under the terms of the GNU General Public License as published by the
#  Free Software Foundation, version 3.
#
#  This program is distributed in the hope that it will be useful, but
#  WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY
#  or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License
#  for more details.
#
#  You should have received a copy of the GNU General Public License along
#  with this program. If not, see <https://www.gnu.org/licenses/>.
# *****************************************************************************
#
#  Adds a toolbar button that opens a modal dialog to sequentially number
#  points based on a route line. The core numbering logic is unchanged from
#  the validated standalone script.
# *****************************************************************************
import os

from qgis.PyQt.QtWidgets import (QDialog, QDoubleSpinBox, QSpinBox, QCheckBox,
                                 QFormLayout, QDialogButtonBox, QMessageBox,
                                 QLabel, QAction)
from qgis.PyQt.QtGui import QIcon
from qgis.gui import QgsMapLayerComboBox, QgsFieldComboBox
from qgis.core import (QgsProject, QgsMapLayerProxyModel, QgsDistanceArea,
                       QgsGeometry, QgsPointXY)


# -------------------- CORE NUMBERING LOGIC --------------------
def numerar_ruta(CAPA_PUNTOS, CAMPO, CAPA_LINEA, LINEA_ID,
                 TOLERANCIA_M, INICIO, SOLO_NULOS):
    """Number points along a route line.

    Each point that lies within TOLERANCIA_M of the line is projected onto
    the line and sorted by along-line distance from the line start. Points
    sharing the same location share the same number. If the first point in
    the sequence is already numbered (junction with a previous segment),
    that number is preserved and numbering continues from there.
    """
    proj = QgsProject.instance()
    pts = proj.mapLayersByName(CAPA_PUNTOS)[0]
    lin = proj.mapLayersByName(CAPA_LINEA)[0]
    idx = pts.fields().indexOf(CAMPO)
    if idx == -1:
        raise Exception(
            "Field '%s' does not exist in layer '%s'" % (CAMPO, CAPA_PUNTOS))

    d = QgsDistanceArea()
    d.setSourceCrs(pts.crs(), proj.transformContext())
    d.setEllipsoid("WGS84")

    # Pick the line geometry for this segment
    if LINEA_ID is not None:
        line_geom = lin.getFeature(LINEA_ID).geometry()
    elif lin.selectedFeatureCount() > 0:
        line_geom = lin.selectedFeatures()[0].geometry()
    else:
        line_geom = next(lin.getFeatures()).geometry()

    # Collect points within tolerance of the line
    candidatos = []
    for f in pts.getFeatures():
        p = f.geometry().asPoint()
        pg = QgsGeometry.fromPointXY(QgsPointXY(p.x(), p.y()))
        np = line_geom.nearestPoint(pg).asPoint()
        dist = d.measureLine(QgsPointXY(p.x(), p.y()),
                             QgsPointXY(np.x(), np.y()))
        if dist <= TOLERANCIA_M:
            along = line_geom.lineLocatePoint(pg)
            candidatos.append({'fidint': f.id(), 'fid': f['fid'],
                               'along': round(along, 9)})

    candidatos.sort(key=lambda r: (r['along'], r['fid']))

    # Build the numbering: same along-location -> same number;
    # if first location is already numbered (junction), keep that number
    secuencia, ultimo, primero = {}, None, True
    num = INICIO - 1
    for c in candidatos:
        actual = pts.getFeature(c['fidint'])[CAMPO]
        ya = actual is not None and str(actual) != 'NULL'
        if c['along'] != ultimo:
            if primero and ya:
                num = int(actual)
            else:
                num += 1
            ultimo = c['along']
        primero = False
        secuencia[c['fidint']] = num

    # Write
    pts.startEditing()
    escritos = 0
    for fidint, n in secuencia.items():
        if SOLO_NULOS:
            actual = pts.getFeature(fidint)[CAMPO]
            if actual is not None and str(actual) != 'NULL':
                continue
        pts.changeAttributeValue(fidint, idx, n)
        escritos += 1
    pts.commitChanges()

    return escritos, len(secuencia), num


# -------------------- MODAL DIALOG --------------------
class DialogoNumerarRuta(QDialog):
    """Modal dialog that exposes the plugin configuration as form fields."""

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.setWindowTitle("Numerar Ruta")
        self.setMinimumWidth(360)
        form = QFormLayout(self)

        # Points layer selector (point layers only)
        self.cbo_pts = QgsMapLayerComboBox()
        self.cbo_pts.setFilters(QgsMapLayerProxyModel.PointLayer)

        # Field selector (refreshes when the points layer changes)
        self.cbo_campo = QgsFieldComboBox()
        self.cbo_campo.setLayer(self.cbo_pts.currentLayer())
        self.cbo_pts.layerChanged.connect(self.cbo_campo.setLayer)

        # Line layer selector
        self.cbo_linea = QgsMapLayerComboBox()
        self.cbo_linea.setFilters(QgsMapLayerProxyModel.LineLayer)

        self.spin_tol = QDoubleSpinBox()
        self.spin_tol.setRange(0.1, 100000)
        self.spin_tol.setDecimals(1)
        self.spin_tol.setValue(5.0)
        self.spin_tol.setSuffix(" m")

        self.spin_ini = QSpinBox()
        self.spin_ini.setRange(0, 9999999)
        self.spin_ini.setValue(1)

        self.chk_nulos = QCheckBox("Do not overwrite already-numbered points")
        self.chk_nulos.setChecked(True)

        nota = QLabel("The line used is the SELECTED feature in the line "
                      "layer;\nif there is no selection, the first feature "
                      "is used.")
        nota.setStyleSheet("color: gray; font-size: 11px;")

        form.addRow("Points layer:", self.cbo_pts)
        form.addRow("Field to number:", self.cbo_campo)
        form.addRow("Line layer:", self.cbo_linea)
        form.addRow("Tolerance:", self.spin_tol)
        form.addRow("Start at:", self.spin_ini)
        form.addRow(self.chk_nulos)
        form.addRow(nota)

        botones = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.button(QDialogButtonBox.Ok).setText("Number")
        botones.button(QDialogButtonBox.Cancel).setText("Cancel")
        botones.accepted.connect(self.ejecutar)
        botones.rejected.connect(self.reject)
        form.addRow(botones)

    def ejecutar(self):
        capa_pts = self.cbo_pts.currentLayer()
        capa_lin = self.cbo_linea.currentLayer()
        campo = self.cbo_campo.currentField()

        if not capa_pts or not capa_lin or not campo:
            QMessageBox.warning(
                self, "Missing data",
                "Select points layer, field and line layer.")
            return
        try:
            escritos, total, ultimo = numerar_ruta(
                CAPA_PUNTOS=capa_pts.name(),
                CAMPO=campo,
                CAPA_LINEA=capa_lin.name(),
                LINEA_ID=None,
                TOLERANCIA_M=self.spin_tol.value(),
                INICIO=self.spin_ini.value(),
                SOLO_NULOS=self.chk_nulos.isChecked(),
            )
            QMessageBox.information(
                self, "Done",
                "Points on line: %d\nWritten: %d\nLast number: %d"
                % (total, escritos, ultimo))
            capa_pts.triggerRepaint()
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))


# -------------------- PLUGIN (toolbar button + menu entry) --------------------
class NumerarRutaPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None

    def initGui(self):
        icon_path = os.path.join(os.path.dirname(__file__), "icon.svg")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()
        self.action = QAction(icon, "Numerar Ruta", self.iface.mainWindow())
        self.action.setToolTip("Number points along a route line")
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToVectorMenu("Numerar Ruta", self.action)

    def unload(self):
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginVectorMenu("Numerar Ruta", self.action)

    def run(self):
        dlg = DialogoNumerarRuta(self.iface, self.iface.mainWindow())
        dlg.exec_()
