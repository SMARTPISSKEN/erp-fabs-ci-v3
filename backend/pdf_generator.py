"""
Module de génération PDF pour Factures et Commandes
Utilise ReportLab pour créer des PDFs professionnels
"""
from io import BytesIO
from datetime import datetime
from typing import Optional, List, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.pdfgen import canvas
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT


def format_fcfa(montant: float) -> str:
    """Formate un montant en FCFA avec séparateurs de milliers"""
    return f"{montant:,.0f} FCFA".replace(",", " ")


def generate_facture_pdf(facture_data: Dict, lignes: List[Dict], client_data: Dict) -> BytesIO:
    """
    Génère un PDF de facture professionnelle
    
    Args:
        facture_data: Données de la facture (reference, date, montants, etc.)
        lignes: Liste des lignes de facture
        client_data: Données du client
    
    Returns:
        BytesIO: Buffer contenant le PDF
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    # Styles
    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#0A2540'),
        spaceAfter=12,
        alignment=TA_CENTER
    )
    
    style_normal = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black
    )
    
    style_bold = ParagraphStyle(
        'CustomBold',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        fontName='Helvetica-Bold'
    )
    
    # Contenu du PDF
    story = []
    
    # En-tête : Logo et coordonnées FABS-CI
    story.append(Paragraph("<b>EDITIONS FABS-CI</b>", style_title))
    story.append(Paragraph(
        "Bingerville, Quartier N'Gotto, Immeuble Cité Angan A. fils et petits-fils, RDC, BP 693",
        ParagraphStyle('center', parent=style_normal, alignment=TA_CENTER)
    ))
    story.append(Paragraph(
        "Tél: +225 07 59 73 71 23 / +225 21 22 80 09 95 | Email: edition693fabs@gmail.com",
        ParagraphStyle('center', parent=style_normal, alignment=TA_CENTER)
    ))
    story.append(Spacer(1, 0.5*cm))
    
    # Titre du document
    doc_type = "FACTURE" if facture_data.get("type_facture") == "facture" else "AVOIR"
    story.append(Paragraph(
        f"<b>{doc_type}</b>",
        ParagraphStyle('title2', parent=styles['Heading2'], alignment=TA_CENTER, textColor=colors.HexColor('#FF6200'))
    ))
    story.append(Spacer(1, 0.5*cm))
    
    # Informations facture et client (2 colonnes)
    info_data = [
        [
            Paragraph(f"<b>Facture N°:</b> {facture_data['reference']}", style_normal),
            Paragraph(f"<b>Client:</b> {client_data.get('nom', 'N/A')}", style_normal)
        ],
        [
            Paragraph(f"<b>Date:</b> {facture_data.get('date_facture', 'N/A')}", style_normal),
            Paragraph(f"<b>Adresse:</b> {client_data.get('adresse', 'N/A')}", style_normal)
        ],
        [
            Paragraph(f"<b>Échéance:</b> {facture_data.get('date_echeance', 'N/A')}", style_normal),
            Paragraph(f"<b>Ville:</b> {client_data.get('ville', 'N/A')}", style_normal)
        ]
    ]
    
    if facture_data.get('representant'):
        info_data.append([
            Paragraph(f"<b>Représentant:</b> {facture_data['representant']}", style_normal),
            ""
        ])
    
    info_table = Table(info_data, colWidths=[8*cm, 8*cm])
    info_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 0.8*cm))
    
    # Tableau des articles
    table_data = [
        ['Qté', 'Article', 'Description', 'Prix unit.', 'Remise', 'Total']
    ]
    
    for ligne in lignes:
        table_data.append([
            str(ligne['quantite']),
            ligne.get('designation', '')[:30],
            ligne.get('designation', '')[:40],
            format_fcfa(ligne['prix_unitaire']),
            f"{ligne.get('remise_ligne', 0)}%",
            format_fcfa(ligne.get('montant_ht', 0))
        ])
    
    articles_table = Table(table_data, colWidths=[1.5*cm, 3*cm, 5*cm, 2.5*cm, 2*cm, 3*cm])
    articles_table.setStyle(TableStyle([
        # En-tête
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0A2540')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        
        # Corps du tableau
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ALIGN', (0, 1), (0, -1), 'CENTER'),  # Qté
        ('ALIGN', (3, 1), (-1, -1), 'RIGHT'),  # Prix et totaux
        
        # Bordures
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(articles_table)
    story.append(Spacer(1, 0.5*cm))
    
    # Totaux
    totaux_data = [
        ['Montant HT:', format_fcfa(facture_data.get('montant_ht', 0))],
        ['TVA (18%):', format_fcfa(facture_data.get('montant_tva', 0))],
        ['', ''],
        ['<b>TOTAL TTC:</b>', f"<b>{format_fcfa(facture_data.get('montant_ttc', 0))}</b>"],
    ]
    
    totaux_table = Table(totaux_data, colWidths=[12*cm, 4*cm])
    totaux_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (0, -2), 'Helvetica'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('FONTSIZE', (0, -1), (-1, -1), 12),
        ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#FF6200')),
        ('LINEABOVE', (1, -1), (1, -1), 2, colors.HexColor('#0A2540')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(totaux_table)
    story.append(Spacer(1, 1*cm))
    
    # Notes/commentaires
    if facture_data.get('notes'):
        story.append(Paragraph(f"<b>Notes:</b> {facture_data['notes']}", style_normal))
        story.append(Spacer(1, 0.5*cm))
    
    # Pied de page
    story.append(Spacer(1, 1*cm))
    story.append(Paragraph(
        "Veuillez nous contacter pour plus d'informations sur les options de paiement.",
        ParagraphStyle('footer', parent=style_normal, alignment=TA_CENTER, fontSize=9, textColor=colors.grey)
    ))
    story.append(Paragraph(
        "<b>Nous vous remercions de votre confiance.</b>",
        ParagraphStyle('thanks', parent=style_normal, alignment=TA_CENTER, fontSize=9)
    ))
    story.append(Paragraph(
        "« Les livres sont des fenêtres par lesquelles on regarde le monde »",
        ParagraphStyle('slogan', parent=style_normal, alignment=TA_CENTER, fontSize=8, textColor=colors.grey, fontName='Helvetica-Oblique')
    ))
    
    # Construction du PDF
    doc.build(story)
    buffer.seek(0)
    return buffer


def generate_commande_pdf(commande_data: Dict, lignes: List[Dict], client_data: Dict) -> BytesIO:
    """
    Génère un PDF de commande/bon de commande
    
    Args:
        commande_data: Données de la commande
        lignes: Liste des lignes de commande
        client_data: Données du client
    
    Returns:
        BytesIO: Buffer contenant le PDF
    """
    # Réutiliser la même logique que facture avec quelques adaptations
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#0A2540'),
        spaceAfter=12,
        alignment=TA_CENTER
    )
    
    style_normal = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black
    )
    
    story = []
    
    # En-tête
    story.append(Paragraph("<b>EDITIONS FABS-CI</b>", style_title))
    story.append(Paragraph(
        "Bingerville, Quartier N'Gotto, Immeuble Cité Angan A. fils et petits-fils, RDC, BP 693",
        ParagraphStyle('center', parent=style_normal, alignment=TA_CENTER)
    ))
    story.append(Paragraph(
        "Tél: +225 07 59 73 71 23 / +225 21 22 80 09 95 | Email: edition693fabs@gmail.com",
        ParagraphStyle('center', parent=style_normal, alignment=TA_CENTER)
    ))
    story.append(Spacer(1, 0.5*cm))
    
    # Titre
    story.append(Paragraph(
        "<b>BON DE COMMANDE</b>",
        ParagraphStyle('title2', parent=styles['Heading2'], alignment=TA_CENTER, textColor=colors.HexColor('#FF6200'))
    ))
    story.append(Spacer(1, 0.5*cm))
    
    # Informations
    info_data = [
        [
            Paragraph(f"<b>Commande N°:</b> {commande_data['reference']}", style_normal),
            Paragraph(f"<b>Client:</b> {client_data.get('nom', 'N/A')}", style_normal)
        ],
        [
            Paragraph(f"<b>Date:</b> {commande_data.get('date_commande', 'N/A')}", style_normal),
            Paragraph(f"<b>Adresse facturation:</b> {commande_data.get('adresse_facturation', client_data.get('adresse', 'N/A'))}", style_normal)
        ],
        [
            Paragraph(f"<b>Statut:</b> {commande_data.get('statut', 'N/A').upper()}", style_normal),
            Paragraph(f"<b>Adresse expédition:</b> {commande_data.get('adresse_expedition', 'Identique')}", style_normal)
        ]
    ]
    
    if commande_data.get('representant'):
        info_data.append([
            Paragraph(f"<b>Représentant:</b> {commande_data['representant']}", style_normal),
            ""
        ])
    
    info_table = Table(info_data, colWidths=[8*cm, 8*cm])
    info_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 0.8*cm))
    
    # Tableau articles
    table_data = [['Qté', 'Article', 'Prix unitaire', 'Remise', 'Total']]
    
    for ligne in lignes:
        subtotal = ligne['quantite'] * ligne['prix_unitaire']
        remise = subtotal * (ligne.get('remise_ligne', 0) / 100)
        total = subtotal - remise
        
        table_data.append([
            str(ligne['quantite']),
            ligne.get('produit_titre', ligne.get('produit_id', ''))[:50],
            format_fcfa(ligne['prix_unitaire']),
            f"{ligne.get('remise_ligne', 0)}%",
            format_fcfa(total)
        ])
    
    articles_table = Table(table_data, colWidths=[2*cm, 8*cm, 3*cm, 2*cm, 3*cm])
    articles_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0A2540')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ALIGN', (0, 1), (0, -1), 'CENTER'),
        ('ALIGN', (2, 1), (-1, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(articles_table)
    story.append(Spacer(1, 0.5*cm))
    
    # Totaux
    totaux_data = [
        ['Montant HT:', format_fcfa(commande_data.get('montant_ht', 0))],
        ['Remise globale:', format_fcfa(commande_data.get('montant_remise', 0))],
        ['', ''],
        ['<b>TOTAL:</b>', f"<b>{format_fcfa(commande_data.get('montant_total', 0))}</b>"],
    ]
    
    totaux_table = Table(totaux_data, colWidths=[12*cm, 4*cm])
    totaux_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, -1), (-1, -1), 12),
        ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#FF6200')),
        ('LINEABOVE', (1, -1), (1, -1), 2, colors.HexColor('#0A2540')),
    ]))
    story.append(totaux_table)
    story.append(Spacer(1, 1*cm))
    
    # Notes
    if commande_data.get('notes'):
        story.append(Paragraph(f"<b>Commentaires:</b> {commande_data['notes']}", style_normal))
        story.append(Spacer(1, 0.5*cm))
    
    # Pied de page
    story.append(Spacer(1, 1*cm))
    story.append(Paragraph(
        "<b>Nous vous remercions de votre confiance.</b>",
        ParagraphStyle('thanks', parent=style_normal, alignment=TA_CENTER, fontSize=10)
    ))
    story.append(Paragraph(
        "« Les livres sont des fenêtres par lesquelles on regarde le monde »",
        ParagraphStyle('slogan', parent=style_normal, alignment=TA_CENTER, fontSize=8, textColor=colors.grey, fontName='Helvetica-Oblique')
    ))
    
    doc.build(story)
    buffer.seek(0)
    return buffer
