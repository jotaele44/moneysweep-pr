import { describe, expect, it } from 'vitest'
import { GRID_LEVELS, LEVEL_DIMENSIONS, validateCellId } from './gridCellId'

// The accepted and refused cases match federation/spatial/pr_grid_v2_runtime.py's
// validate_cell_id(cell_id, level=...) for the same inputs.
describe('validateCellId', () => {
  it('accepts canonical Cell_IDs up to the last row and column of each level', () => {
    expect(validateCellId('PRG2:L1:R075:C0234', 'L1')).toBeNull()
    for (const level of GRID_LEVELS) {
      const [rows, columns] = LEVEL_DIMENSIONS[level]
      const last = `PRG2:${level}:R${String(rows - 1).padStart(3, '0')}:C${String(columns - 1).padStart(4, '0')}`
      expect(validateCellId(last, level)).toBeNull()
      expect(validateCellId(`PRG2:${level}:R000:C0000`, level)).toBeNull()
    }
  })

  it('refuses a row or column one past the level bounds', () => {
    expect(validateCellId('PRG2:L1:R134:C0000', 'L1')).toMatch(/out of range for L1/)
    expect(validateCellId('PRG2:L1:R000:C0342', 'L1')).toMatch(/out of range for L1/)
    expect(validateCellId('PRG2:L0:R067:C0000', 'L0')).toMatch(/out of range for L0/)
  })

  it('refuses a Cell_ID whose level differs from the selected level', () => {
    expect(validateCellId('PRG2:L2:R010:C0010', 'L1')).toBe('Cell_ID level L2 does not match the selected level L1.')
  })

  it('refuses malformed and empty input without guessing', () => {
    for (const bad of ['prg2:L1:R075:C0234', 'PRG2:L4:R000:C0000', 'PRG2:L1:R75:C0234', 'PRG2:L1:R075:C234', ' PRG2:L1:R075:C0234', '../L1']) {
      expect(validateCellId(bad, 'L1')).toMatch(/^Malformed V2 Cell_ID/)
    }
    expect(validateCellId('', 'L1')).toMatch(/^Enter a Cell_ID/)
  })
})
