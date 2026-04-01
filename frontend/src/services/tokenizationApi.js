import request from '../utils/request'

/**
 * Tokenization modes for the tokenizer API.
 * @readonly
 * @enum {string}
 */
export const TOKENIZATION_MODES = Object.freeze({
  /** Precise mode: tries to segment sentences accurately, suitable for text analysis */
  PRECISE: 'precise',
  /** Full mode: scans all possible words, fast but may have redundancy */
  FULL: 'full'
})

/**
 * Tokenize text using the backend tokenizer API.
 *
 * @param {string} text - The text to tokenize
 * @param {string} [mode='precise'] - The tokenization mode ('precise' or 'full')
 * @returns {Promise<{tokens: string[], token_count: number, mode: string}>} Tokenization result
 * @throws {Error} When the request fails or validation error occurs
 *
 * @example
 * const result = await tokenize('自然语言处理', 'precise')
 * // result: { tokens: ['自然语言', '处理'], token_count: 2, mode: 'precise' }
 */
export async function tokenize(text, mode = 'precise') {
  const response = await request({
    method: 'POST',
    url: '/api/v1/debug/tokenize',
    data: { text, mode }
  })

  return {
    tokens: response.tokens ?? [],
    token_count: response.token_count ?? 0,
    mode: response.mode ?? mode
  }
}
