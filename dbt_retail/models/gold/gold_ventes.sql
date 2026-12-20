-- Gold : table de faits exploitable (Power BI)
SELECT
    vente_id,
    date_vente::date                          AS date_vente,
    DATE_TRUNC('month', date_vente)::date     AS mois,
    client_id,
    produit,
    categorie,
    pays,
    quantite,
    prix_unitaire::numeric(12,2)              AS prix_unitaire,
    montant::numeric(12,2)                    AS montant,
    statut_paiement,
    (statut_paiement = 'PAYE')                AS est_paye,
    CURRENT_TIMESTAMP                         AS ingested_at
FROM {{ ref('stg_ventes') }}
