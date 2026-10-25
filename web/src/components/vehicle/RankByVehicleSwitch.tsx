import type { VehicleSettings } from '../../lib/vehicleSchema.ts'

export function RankByVehicleSwitch({ settings, onChange, error }: {
  settings: VehicleSettings | null
  onChange: (settings: VehicleSettings) => void
  error: string | null
}) {
  if (!settings) return null
  return <div className="vehicle-rank">
    <label><input type="checkbox" role="switch" checked={settings.rank_by_vehicle} onChange={e => onChange({ ...settings, rank_by_vehicle: e.target.checked })} aria-describedby={error ? 'vehicle-rank-error' : undefined} /> Rank by units per vehicle</label>
    {error && <p id="vehicle-rank-error" role="alert">{error}</p>}
  </div>
}
