// Mirrors federation/spatial/pr_grid_v2_runtime.py (_CELL_ID_RE, LEVEL_DIMENSIONS,
// validate_cell_id) so a malformed Cell_ID is refused before any request; the
// backend still validates every request and fails closed on its own.
export const GRID_LEVELS = ['L0', 'L1', 'L2', 'L3']
export const LEVEL_DIMENSIONS = { L0: [67, 171], L1: [134, 342], L2: [268, 684], L3: [536, 1368] }
const CELL_ID_RE = /^PRG2:(L[0-3]):R([0-9]{3}):C([0-9]{4})$/

// Returns null for a valid Cell_ID at `level`, otherwise the reason it is refused.
export function validateCellId(cellId, level) {
  if (!cellId) return 'Enter a Cell_ID, for example PRG2:L1:R075:C0234.'
  const match = CELL_ID_RE.exec(cellId)
  if (!match) return 'Malformed V2 Cell_ID: expected PRG2:<level>:R<3 digits>:C<4 digits>.'
  const [, cellLevel, rowText, columnText] = match
  const [rows, columns] = LEVEL_DIMENSIONS[cellLevel]
  if (Number(rowText) >= rows || Number(columnText) >= columns) {
    return `Cell_ID out of range for ${cellLevel}: rows run 0–${rows - 1} and columns 0–${columns - 1}.`
  }
  if (cellLevel !== level) return `Cell_ID level ${cellLevel} does not match the selected level ${level}.`
  return null
}
