/**
 * Shared v1 solve contract fixtures (Task 16): the committed
 * `docs/contract/solve-*.v1.example.json` files, re-exported for
 * `web/src/lib/contract.test.ts`. These are the same files `api` asserts
 * against in `api/tests/test_contract.py` and that
 * `scripts/gen_contract.py` generates — the single cross-lane source of
 * truth for the Wire Format example.
 */
import request from '../../../docs/contract/solve-request.v1.example.json'
import result from '../../../docs/contract/solve-result.v1.example.json'

export { request, result }
