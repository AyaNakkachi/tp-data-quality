-- Silver : typage + dedoublonnage (on garde la derniere ingestion par vente_id)
WITH ranked AS (
    SELECT
        vente_id,
        date_vente,
        client_id,
        TRIM(produit)            AS produit,
        TRIM(categorie)          AS categorie,
        TRIM(pays)               AS pays,
        quantite,
        prix_unitaire,
        montant,
        UPPER(TRIM(statut_paiement)) AS statut_paiement,
        ingested_at,
        ROW_NUMBER() OVER (PARTITION BY vente_id ORDER BY ingested_at DESC) AS rn
    FROM {{ source('bronze', 'ventes') }}
)
SELECT vente_id, date_vente, client_id, produit, categorie, pays, quantite,
       prix_unitaire, montant, statut_paiement, ingested_at
FROM ranked
WHERE rn = 1
