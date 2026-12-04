import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { MapPin, Maximize2 } from 'lucide-react'

function InteractiveRouteMap({
  originPoint,
  stops = [],
  selectedStopOrder,
  onSelectStop,
  totalDistance,
  totalDuration,
}) {
  const containerRef = useRef(null)
  const mapRef = useRef(null)
  const layerGroupRef = useRef(null)
  const markersByOrderRef = useRef({})

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return

    const firstValidStop = stops.find(
      (s) => typeof s.lat === 'number' && typeof s.lng === 'number'
    )
    const initialCenter = originPoint?.lat
      ? [originPoint.lat, originPoint.lng]
      : firstValidStop
      ? [firstValidStop.lat, firstValidStop.lng]
      : [4.605, -74.069]

    const map = L.map(containerRef.current, {
      center: initialCenter,
      zoom: 12,
      zoomControl: false,
      scrollWheelZoom: false,
    })

    L.control.zoom({ position: 'bottomright' }).addTo(map)

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    layerGroupRef.current = L.layerGroup().addTo(map)
    mapRef.current = map

    return () => {
      map.remove()
      mapRef.current = null
      layerGroupRef.current = null
      markersByOrderRef.current = {}
    }
  }, [originPoint])

  useEffect(() => {
    const map = mapRef.current
    const group = layerGroupRef.current
    if (!map || !group) return

    group.clearLayers()
    markersByOrderRef.current = {}

    const routeLatLngs = []

    if (originPoint?.lat && originPoint?.lng) {
      routeLatLngs.push([originPoint.lat, originPoint.lng])

      const originIcon = L.divIcon({
        className: 'custom-leaflet-icon',
        html: `<div class="map-pin map-pin--origin" title="Punto de salida: ${originPoint.name}"><span>Salida</span></div>`,
        iconSize: [58, 26],
        iconAnchor: [29, 13],
      })

      L.marker([originPoint.lat, originPoint.lng], { icon: originIcon })
        .bindPopup(
          `<div class="map-popup-simple">
            <span class="map-popup-step">Punto de inicio</span>
            <strong>${originPoint.name}</strong>
          </div>`
        )
        .addTo(group)
    }

    stops.forEach((stop) => {
      if (typeof stop.lat !== 'number' || typeof stop.lng !== 'number') return
      const coords = [stop.lat, stop.lng]
      routeLatLngs.push(coords)

      const isSelected = selectedStopOrder === stop.order

      const stopIcon = L.divIcon({
        className: 'custom-leaflet-icon',
        html: `<div class="map-pin ${
          isSelected ? 'map-pin--active' : ''
        }"><span>${stop.order}</span></div>`,
        iconSize: [34, 34],
        iconAnchor: [17, 17],
      })

      const marker = L.marker(coords, { icon: stopIcon })
        .bindPopup(
          `<div class="map-popup-simple">
            <span class="map-popup-step">Parada ${stop.order} · ${stop.timeSlot}</span>
            <strong>${stop.name}</strong>
            <span>${stop.estimatedCost}</span>
          </div>`
        )
        .on('click', () => {
          onSelectStop?.(stop.order)
        })
        .addTo(group)

      markersByOrderRef.current[stop.order] = marker
    })

    if (routeLatLngs.length > 1) {
      L.polyline(routeLatLngs, {
        color: '#D5A66B',
        weight: 6,
        opacity: 0.45,
      }).addTo(group)

      L.polyline(routeLatLngs, {
        color: '#A85E43',
        weight: 3,
        dashArray: '7, 7',
        opacity: 0.95,
      }).addTo(group)

      const bounds = L.latLngBounds(routeLatLngs)
      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 15 })
    } else if (routeLatLngs.length === 1) {
      map.setView(routeLatLngs[0], 13)
    }
  }, [originPoint, stops, selectedStopOrder, onSelectStop])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !selectedStopOrder) return

    const chosen = stops.find((s) => s.order === selectedStopOrder)
    if (chosen && typeof chosen.lat === 'number') {
      map.flyTo([chosen.lat, chosen.lng], 15, { duration: 0.6 })
      const marker = markersByOrderRef.current[selectedStopOrder]
      marker?.openPopup()
    }
  }, [selectedStopOrder, stops])

  const handleFitFullRoute = () => {
    const map = mapRef.current
    if (!map) return
    const pts = []
    if (originPoint?.lat) pts.push([originPoint.lat, originPoint.lng])
    stops.forEach((s) => {
      if (typeof s.lat === 'number') pts.push([s.lat, s.lng])
    })
    if (pts.length > 1) {
      map.fitBounds(L.latLngBounds(pts), { padding: [40, 40], maxZoom: 15 })
    }
  }

  return (
    <div className="map-card">
      <div className="map-card-header">
        <div className="map-card-title">
          <MapPin size={16} />
          <span>Mapa del recorrido</span>
        </div>

        <button
          type="button"
          className="map-fit-btn"
          onClick={handleFitFullRoute}
        >
          <Maximize2 size={13} />
          <span>Ver ruta completa</span>
        </button>
      </div>

      <div
        ref={containerRef}
        className="map-canvas"
        role="region"
        aria-label="Mapa interactivo con las paradas de tu viaje"
      />

      <div className="map-stops-bar" aria-label="Seleccionar parada en el mapa">
        {stops.map((stop) => {
          const isSelected = selectedStopOrder === stop.order
          return (
            <button
              key={stop.order}
              type="button"
              className={`map-stop-pill ${
                isSelected ? 'map-stop-pill--active' : ''
              }`}
              onClick={() => onSelectStop?.(stop.order)}
            >
              <strong>{stop.order}.</strong>
              <span>{stop.name}</span>
            </button>
          )
        })}
      </div>

      <div className="map-footer-summary">
        <span>Distancia total: <strong>{totalDistance}</strong></span>
        <span>Tiempo estimado: <strong>{totalDuration}</strong></span>
      </div>
    </div>
  )
}

export default InteractiveRouteMap
