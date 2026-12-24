"""A fictional contract that visitors can download, to try an upload. Its wording is not from the benchmark.

Usage: python -m pactlens.web.payroll  (writes the PDF)
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from pactlens.web.sample import TRY

CLAUSES = [
    ('Parties and purpose', [
        'This agreement is between Kestrel Payroll Cloud Private Limited (Kestrel) and Marigold Homeware '
        'Private Limited (Marigold). Both companies are fictional.',
        'Kestrel provides an online service that calculates salaries, prepares payslips and produces the '
        'reports an employer needs at the end of each month.',
    ]),
    ('Starting date and duration', [
        'The service starts on 1 February 2027 and this agreement runs for twenty-four months from that '
        'date. It then ends unless both parties sign a new agreement.',
    ]),
    ('What Marigold receives', [
        'Marigold may add up to 180 employees. Each employee may view their own payslips through a private '
        'page.',
        'Kestrel will import the employee list once at the start, from a spreadsheet in the format shown in'
        ' its help pages.',
    ]),
    ('Subscription', [
        'Marigold shall pay a subscription of INR 9,60,000 for the first year of service. The subscription '
        'covers all 180 employees and every standard report.',
    ]),
    ('Invoices', [
        'Kestrel issues one invoice at the start of each year of service. Marigold shall pay each invoice '
        'within 15 days after the date of the invoice.',
        'A query about one line of an invoice should be raised in writing, with the reason.',
    ]),
    ('Later years', [
        'At the start of the second year Kestrel may raise the subscription by no more than 8% of the '
        'amount charged in the year before.',
    ]),
    ("Marigold's responsibilities", [
        'Marigold is responsible for the salary figures it enters and for checking each payroll run before '
        'approving it.',
        'Passwords must not be shared. Marigold will tell Kestrel promptly if it believes an account has '
        'been misused.',
    ]),
    ('Employee information', [
        'Kestrel uses employee information only to provide the service. It will not sell that information '
        'or use it for advertising.',
        'Information is stored in India. Kestrel keeps a record of which members of its staff have opened '
        "Marigold's account, and why.",
    ]),
    ('Support', [
        'Support is available by email and telephone from 9 am to 7 pm on working days. During the last '
        'three working days of a month, support stays open until 9 pm.',
    ]),
    ('Statutory updates', [
        'Tax slabs and contribution rules change from time to time. Kestrel will update its calculations '
        'before a new rule takes effect, provided the rule has been published in time.',
        'So that these calculations remain current, every customer takes the statutory update service, for '
        'which Marigold shall pay INR 72,000 in each year of service in addition to the subscription. This '
        'amount stays the same throughout the agreement.',
    ]),
    ('Availability', [
        'Kestrel will keep the service available for at least 99.5% of each calendar month. Maintenance '
        'announced two days in advance is not counted as time when the service is unavailable.',
    ]),
    ('Backups', [
        'Kestrel makes a backup every night and keeps it for thirty-five days. It tests whether a backup '
        'can be restored once every quarter.',
    ]),
    ('Changes to the service', [
        'Kestrel may improve the service. If it plans to remove a report that Marigold uses, it will give '
        'notice of ninety days and suggest a replacement.',
    ]),
    ('Ownership', [
        'Kestrel owns the software. Marigold owns the information it enters and the payslips and reports '
        'made from it.',
    ]),
    ('Ending early', [
        'Either party may end this agreement if the other commits a serious breach and does not correct it '
        'within forty-five days of being told about it in writing.',
        'When the agreement ends, Marigold has sixty days to download its records. Kestrel then deletes '
        'them.',
    ]),
    ('Responsibility for loss', [
        'Neither party is responsible for a loss that could not reasonably have been foreseen when this '
        'agreement was signed.',
    ]),
    ('General', [
        'A change to this agreement must be in writing and signed by both parties. The laws of India apply,'
        ' and the courts at Pune will hear any dispute.',
        'This is a fictional contract written for a software demonstration.',
    ]),
]


def main() -> None:
    title = ParagraphStyle('title', fontName='Times-Bold', fontSize=19, leading=24, spaceAfter=6)
    heading = ParagraphStyle('heading', fontName='Times-Bold', fontSize=12.5, leading=16, spaceBefore=11,
                             spaceAfter=3, keepWithNext=True)
    body = ParagraphStyle('body', fontName='Times-Roman', fontSize=11.5, leading=16.5, spaceAfter=5)
    story = [Paragraph('Payroll Service Agreement', title),
             Paragraph('Kestrel Payroll Cloud and Marigold Homeware', body), Spacer(1, 8)]
    for number, (name, paragraphs) in enumerate(CLAUSES, 1):
        story.append(Paragraph(f'{number}. {name}', heading))
        story += [Paragraph(text, body) for text in paragraphs]

    def footer(canvas, page) -> None:
        canvas.setFont('Times-Roman', 9)
        canvas.drawCentredString(297, 34, f'Payroll Service Agreement, page {page.page}')

    SimpleDocTemplate(str(TRY), pagesize=A4, leftMargin=74, rightMargin=74, topMargin=66, bottomMargin=70,
                      title='Payroll Service Agreement', invariant=1).build(story, footer, footer)
    print(f'Wrote {TRY}')


if __name__ == '__main__':
    main()
