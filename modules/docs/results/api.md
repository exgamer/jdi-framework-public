# Template: API operation

Type `reference`. Rules — slot `docs.guides` (`doc-api`). The contract is the source: fill these fields in the OpenAPI file; a page is generated from it.

````yaml
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      description: |
        Creates an order in status `pending` and reserves the items.
        Idempotent by the `Idempotency-Key` header for 24 h.
      tags: [Orders]
      security:
        - bearerAuth: [orders:write]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Any unique string per order attempt; a repeat returns the first response.
          schema: {type: string, maxLength: 64}
      requestBody:
        required: true
        content:
          application/json:
            schema: {$ref: '#/components/schemas/OrderCreate'}
            example: {items: [{sku: "SKU-1", quantity: 2}], comment: "Leave at the door"}
      responses:
        '201':
          description: Created.
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
              example: {id: "6f1c0d2e-0000-4000-8000-000000000001", status: pending}
        '401': {$ref: '#/components/responses/Unauthorized'}
        '409':
          description: "`out_of_stock` — an item has fewer units than asked; reduce the quantity. Do not retry as is."
          content:
            application/problem+json:
              schema: {$ref: '#/components/schemas/Problem'}
        '422': {$ref: '#/components/responses/ValidationError'}
        '429': {$ref: '#/components/responses/RateLimited'}
````

Every operation: summary, description with side effects and idempotency, security with scope, every parameter with limits, request and response examples, every error the client handles.
