/**
 * Shared v2 case-design contract fixtures (task P8): the committed
 * `docs/contract/case-design-*.v2.example.json` and `catalog.v2.json`
 * files, re-exported for `web/src/lib/caseContract.test.ts`. These are
 * the same files `api` asserts against in `api/tests/test_contract_v2.py`
 * and that `scripts/gen_contract.py` generates — the single cross-lane
 * source of truth for the Wire Format v2 example and catalog.
 */
import request from '../../../docs/contract/case-design-request.v2.example.json'
import result from '../../../docs/contract/case-design-result.v2.example.json'
import catalog from '../../../docs/contract/catalog.v2.json'

export { request, result, catalog }
