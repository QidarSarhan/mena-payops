const demo = {
  "fields": [
    "amount_cents",
    "created_at",
    "currency",
    "error_occured",
    "has_parent_transaction",
    "id",
    "integration_id",
    "is_3d_secure",
    "is_auth",
    "is_capture",
    "is_refunded",
    "is_standalone_payment",
    "is_voided",
    "order.id",
    "owner",
    "pending",
    "source_data.pan",
    "source_data.sub_type",
    "source_data.type",
    "success"
  ],
  "body": {
    "id": 2556706,
    "pending": false,
    "amount_cents": 100,
    "success": true,
    "is_auth": false,
    "is_capture": false,
    "is_standalone_payment": true,
    "is_voided": false,
    "is_refunded": false,
    "is_3d_secure": true,
    "integration_id": 6741,
    "has_parent_transaction": false,
    "order": {
      "id": 4778239
    },
    "created_at": "2020-03-25T18:39:44.719228",
    "currency": "OMR",
    "source_data": {
      "pan": "2346",
      "type": "card",
      "sub_type": "MasterCard"
    },
    "error_occured": false,
    "owner": 4705
  },
  "secret": "test_secret_not_a_real_key",
  "received": "5c047741101544a6728f32969e287dcb5a7835e7e2ef842ac81376f3f74a08740be78293a04a3bd87a27a64aafce6ebd2a4d5db2c8e63955b2adce41547874b8"
};
