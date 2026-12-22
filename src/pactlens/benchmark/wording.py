"""Contract language: five templates, each with its own voice for every commercial clause."""
from dataclasses import dataclass

WORDS = {4: 'four', 5: 'five', 6: 'six', 30: 'thirty', 45: 'forty-five', 60: 'sixty',
         1: 'one', 2: 'two', 3: 'three'}


def western(rupees: int) -> str:
    return f'{rupees:,}'


def indian(rupees: int) -> str:
    s = str(rupees)
    head, tail = s[:-3], s[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ','.join([*parts, tail])


@dataclass(frozen=True)
class Voice:
    vendor: str
    product: str
    title: str
    supplier: str       # how the contract refers to each party
    customer: str
    money: str          # prefix
    grouping: object
    number: str         # clause number style
    font: str
    size: float
    clauses: dict       # clause key -> (heading, text)
    position: dict      # clause key -> place in the document, 0 start to 1 end


VOICES = (
    Voice('Northwind Ledger Pvt Ltd', 'Ledger Cloud', 'Master Subscription Agreement',
          'the Supplier', 'the Customer', 'INR ', western, '{n}.', 'Helvetica', 10.5, {
        'fee_annual': ('Subscription fee', 'The Customer shall pay a subscription fee of {fee} per year.'),
        'fee_monthly': ('Subscription fee', 'The Customer shall pay a subscription fee of {fee} per month, billed for every month of the term.'),
        'included': ('Fee inclusions', 'The subscription fee includes maintenance and standard support, and no other charge is compulsory.'),
        'mandatory': ('Maintenance programme', 'Every Customer must enrol in the maintenance programme at {extra} per year, and this amount does not change during the term.'),
        'unpriced': ('Maintenance programme', 'Every Customer must enrol in the maintenance programme, which is charged at the rates of the Supplier in force at the time.'),
        'exclusion': ('Items outside the fee', 'Charges listed in the schedules are separate from the subscription fee and are payable in addition to it.'),
        'increase_pct': ('Annual adjustment', 'On each anniversary the Supplier may raise the subscription fee by no more than {inc} of the fee for the previous year.'),
        'increase_override': ('Special pricing condition', 'Despite the clause titled Annual adjustment, the limit on yearly increases of the subscription fee under this agreement is {inc}.'),
        'increase_vague': ('Annual adjustment', 'On each anniversary the Supplier may raise the subscription fee in line with prevailing market conditions.'),
        'payment_days': ('Payment', 'The Customer shall pay each valid invoice within {days} days of receiving it.'),
        'payment_override': ('Special payment condition', 'Despite the clause titled Payment, invoices under this agreement fall due {days} days after receipt.'),
        'payment_vague': ('Payment', 'The Customer shall pay each valid invoice promptly after receiving it.'),
        'uptime_pct': ('Service availability', 'The Supplier guarantees that the service will be available for at least {up} of each calendar month.'),
        'uptime_downtime': ('Service availability', 'The Supplier guarantees that the service will not be unavailable for more than {down} of any calendar month.'),
        'uptime_override': ('Availability for this order', 'Despite the clause titled Service availability, the guaranteed monthly availability for this order is {up}.'),
        'uptime_vague': ('Service availability', 'The Supplier will use commercially reasonable efforts to keep the service available at all times.'),
        'term_months': ('Term', 'This agreement starts on the effective date and continues for a committed term of {months} months.'),
        'term_years': ('Term', 'This agreement starts on the effective date and continues for a committed term of {years}.'),
    }, {'term': .02, 'fee': .04, 'included': .05, 'increase': .08, 'payment': .10, 'uptime': .35,
        'exclusion': .60, 'extra': .82, 'increase_override': .93, 'payment_override': .94, 'uptime_override': .95}),

    Voice('Bluepeak Systems', 'Peakboard', 'Software Services Contract',
          'Bluepeak', 'the Client', 'Rs. ', indian, 'Article {n}', 'Times-Roman', 11.5, {
        'fee_annual': ('Charges', 'In return for access to Peakboard, the Client pays Bluepeak {fee} for each contract year.'),
        'fee_monthly': ('Charges', 'In return for access to Peakboard, the Client pays Bluepeak {fee} in each month of the contract.'),
        'included': ('What the charges cover', 'Upkeep of the platform is covered by the charges above, and the Client has no other obligatory cost.'),
        'mandatory': ('Platform upkeep', 'Platform upkeep is obligatory for all clients. It costs {extra} annually, a figure that is fixed until the contract ends.'),
        'unpriced': ('Platform upkeep', 'Platform upkeep is obligatory for all clients. Bluepeak will notify the Client of the cost at the start of each year.'),
        'exclusion': ('Relationship between charges', 'Amounts set out in an annex are owed on top of the charges for access to Peakboard.'),
        'increase_pct': ('Price review', 'Bluepeak may review the access charges once a year, and any rise is limited to {inc} over the preceding year.'),
        'increase_override': ('Variation to price review', 'For the Client named in this contract, the yearly limit in the price review article is replaced by {inc}.'),
        'increase_vague': ('Price review', 'Bluepeak may review the access charges once a year and will apply a fair and reasonable rise.'),
        'payment_days': ('Settlement of invoices', 'Invoices are settled by the Client no later than {days} days from the date of receipt.'),
        'payment_override': ('Variation to settlement', 'For the Client named in this contract, the settlement period for invoices is replaced by {days} days from receipt.'),
        'payment_vague': ('Settlement of invoices', 'Invoices are settled by the Client in accordance with the usual credit practice of Bluepeak.'),
        'uptime_pct': ('Availability commitment', 'Bluepeak commits to monthly availability of {up} or better.'),
        'uptime_downtime': ('Availability commitment', 'Bluepeak commits that total outage in a month will stay at or below {down} of the minutes in that month.'),
        'uptime_override': ('Variation to availability', 'For the Client named in this contract, the monthly availability commitment is replaced by {up}.'),
        'uptime_vague': ('Availability commitment', 'Bluepeak aims to provide a highly available platform that meets industry standards.'),
        'term_months': ('Duration', 'The contract runs for {months} months from the start date and cannot be shortened by the Client for convenience.'),
        'term_years': ('Duration', 'The contract runs for {years} from the start date and cannot be shortened by the Client for convenience.'),
    }, {'uptime': .03, 'term': .12, 'fee': .20, 'included': .21, 'payment': .28, 'increase': .45,
        'exclusion': .30, 'extra': .90, 'increase_override': .85, 'payment_override': .86, 'uptime_override': .88}),

    Voice('Tessera Analytics Limited', 'Tessera Insight', 'Enterprise Licence and Support Terms',
          'Licensor', 'Licensee', 'INR ', indian, '{n}.0', 'Helvetica', 10, {
        'fee_annual': ('Licence charges', 'Licensee will be invoiced a recurring annual licence charge equal to {fee}.'),
        'fee_monthly': ('Licence charges', 'Licensee will be invoiced a recurring monthly licence charge equal to {fee}.'),
        'included': ('Scope of licence charges', 'Continuous care is part of the licence charge. Licensee is not required to buy anything else.'),
        'mandatory': ('Continuous care', 'Subscription to continuous care is a condition of using Tessera Insight. The yearly price of continuous care is {extra} and is not subject to indexation.'),
        'unpriced': ('Continuous care', 'Subscription to continuous care is a condition of using Tessera Insight. Its yearly price is stated in a rate card available on request.'),
        'exclusion': ('Construction of charges', 'References to the licence charge do not include any amount payable under a service exhibit.'),
        'increase_pct': ('Indexation', 'The licence charge is indexed yearly. Indexation will not exceed {inc} per year, compounding.'),
        'increase_override': ('Amendment of indexation', 'The maximum yearly indexation of the licence charge is amended to {inc}, and the earlier figure no longer applies.'),
        'increase_vague': ('Indexation', 'The licence charge is indexed yearly by a percentage that Licensor determines and publishes.'),
        'payment_days': ('Credit terms', 'Undisputed invoices are due {days} days after Licensee receives them.'),
        'payment_override': ('Amendment of credit terms', 'The due date for invoices is amended to {days} days after receipt, and the earlier period no longer applies.'),
        'payment_vague': ('Credit terms', 'Undisputed invoices are due on the date Licensor prints on the invoice.'),
        'uptime_pct': ('Service level', 'Licensor will maintain an uptime percentage of not less than {up} measured monthly.'),
        'uptime_downtime': ('Service level', 'Licensor will ensure that downtime, measured monthly, does not exceed {down}.'),
        'uptime_override': ('Amendment of service level', 'The uptime percentage is amended to {up} measured monthly, and the earlier figure no longer applies.'),
        'uptime_vague': ('Service level', 'Licensor will maintain an uptime percentage consistent with its published targets, which may change.'),
        'term_months': ('Initial term', 'The initial term is {months} months, during which Licensee remains liable for all licence charges.'),
        'term_years': ('Initial term', 'The initial term is {years}, during which Licensee remains liable for all licence charges.'),
    }, {'fee': .05, 'included': .06, 'term': .07, 'payment': .30, 'exclusion': .33, 'increase': .50, 'uptime': .55,
        'extra': .75, 'increase_override': .97, 'payment_override': .97, 'uptime_override': .97}),

    Voice('Copperline Software', 'Copperline Desk', 'Online Service Terms',
          'we', 'you', 'Rs ', western, 'Section {n}', 'Times-Roman', 12, {
        'fee_annual': ('What you pay', 'Your plan costs {fee} a year.'),
        'fee_monthly': ('What you pay', 'Your plan costs {fee} a month for as long as these terms run.'),
        'included': ('No surprises', 'Your plan price already covers essential care, and there is nothing else you have to buy.'),
        'mandatory': ('Essential care', 'All accounts on your plan need essential care, which we bill at {extra} a year. We will not change that price before your commitment ends.'),
        'unpriced': ('Essential care', 'All accounts on your plan need essential care, which we bill separately. Ask your account manager for the current price.'),
        'exclusion': ('Extras', 'If an appendix lists a price, that price is not part of what you pay for your plan.'),
        'increase_pct': ('Price changes', 'We can put your plan price up once every 12 months, by {inc} at most.'),
        'increase_override': ('Changes to the standard terms', 'The section on price changes is different for you: the most we can put your plan price up each year is {inc}.'),
        'increase_vague': ('Price changes', 'We can put your plan price up once every 12 months if our costs change.'),
        'payment_days': ('When you pay', 'You have {days} days from getting an invoice to pay it.'),
        'payment_override': ('Changes to the standard terms', 'The section on when you pay is different for you: you have {days} days from getting an invoice to pay it.'),
        'payment_vague': ('When you pay', 'Please pay each invoice as soon as you reasonably can after getting it.'),
        'uptime_pct': ('Keeping things running', 'We promise the service will be up {up} of the time each month.'),
        'uptime_downtime': ('Keeping things running', 'We promise the service will be down for no more than {down} of the time each month.'),
        'uptime_override': ('Changes to the standard terms', 'The section on keeping things running is different for you: our monthly uptime promise is {up}.'),
        'uptime_vague': ('Keeping things running', 'We work hard to keep the service up around the clock.'),
        'term_months': ('How long this lasts', 'You are signing up for {months} months.'),
        'term_years': ('How long this lasts', 'You are signing up for {years}.'),
    }, {'term': .02, 'uptime': .15, 'increase': .22, 'fee': .40, 'included': .41, 'payment': .42, 'exclusion': .70,
        'extra': .96, 'increase_override': .80, 'payment_override': .81, 'uptime_override': .82}),

    Voice('Halden Grid Technologies LLP', 'Halden Grid', 'Order Form and General Conditions',
          'Provider', 'Subscriber', 'INR ', indian, 'GC-{n}', 'Helvetica', 11, {
        'fee_annual': ('Order value', 'Recurring order value: {fee} per annum, exclusive of taxes.'),
        'fee_monthly': ('Order value', 'Recurring order value: {fee} per calendar month, exclusive of taxes.'),
        'included': ('Completeness of order value', 'The recurring order value is all-inclusive. Operational assurance is supplied at no additional cost.'),
        'mandatory': ('Operational assurance', 'Provider shall supply, and Subscriber shall purchase, operational assurance for {extra} per annum, held constant throughout the committed period.'),
        'unpriced': ('Operational assurance', 'Provider shall supply, and Subscriber shall purchase, operational assurance on a time and materials basis.'),
        'exclusion': ('Interpretation of order value', 'The recurring order value is stated before any sum arising under the attachments.'),
        'increase_pct': ('Escalation', 'The recurring order value may escalate on each anniversary, subject to a ceiling of {inc} of the value then in force.'),
        'increase_override': ('Negotiated deviations', 'Deviation from the general conditions: the ceiling on yearly escalation is {inc}.'),
        'increase_vague': ('Escalation', 'The recurring order value may escalate on each anniversary to reflect inflation and other relevant factors.'),
        'payment_days': ('Payment terms', 'Payment terms: net {days} days from receipt of invoice.'),
        'payment_override': ('Negotiated deviations', 'Deviation from the general conditions: payment terms are net {days} days from receipt of invoice.'),
        'payment_vague': ('Payment terms', 'Payment terms: as agreed between the finance teams of the parties from time to time.'),
        'uptime_pct': ('Availability', 'Provider warrants monthly availability of no less than {up}.'),
        'uptime_downtime': ('Availability', 'Provider warrants that monthly unavailability will not exceed {down}.'),
        'uptime_override': ('Negotiated deviations', 'Deviation from the general conditions: warranted monthly availability is {up}.'),
        'uptime_vague': ('Availability', 'Provider warrants availability appropriate to the nature of the service.'),
        'term_months': ('Committed period', 'Committed period: {months} months from activation.'),
        'term_years': ('Committed period', 'Committed period: {years} from activation.'),
    }, {'fee': .01, 'term': .015, 'payment': .02, 'included': .03, 'uptime': .40, 'increase': .48, 'exclusion': .52,
        'extra': .78, 'increase_override': .90, 'payment_override': .91, 'uptime_override': .92}),
)

# In every contract. They contain numbers that a careless extractor will pick up.
DISTRACTORS = (
    (.18, 'Optional training', 'Training workshops are optional and cost {small} per session if ordered.'),
    (.25, 'Late payment', 'Overdue amounts carry interest at 1.5% per month until they are paid.'),
    (.38, 'Support response', 'Urgent support requests receive a first response within 4 hours on 95% of occasions.'),
    (.58, 'Ending for breach', 'Either party may end this arrangement if the other fails to correct a material breach within 20 days of written notice.'),
    (.62, 'Limit of liability', 'The total liability of either party is limited to {large} in aggregate.'),
    (.66, 'Renewal', 'After the committed period, renewal requires written agreement signed by both parties.'),
    (.72, 'Return of data', 'Stored data can be exported for 90 days after the arrangement ends.'),
    (.98, 'Governing law', 'The laws of India govern this document.'),
)

COMPONENTS = ('access control', 'account administration', 'alerting', 'application interfaces', 'approval routing',
    'archiving', 'audit history', 'backup', 'batch import', 'bulk editing', 'calendar sync', 'change logging',
    'configuration', 'custom fields', 'dashboards', 'data export', 'directory sync', 'document storage',
    'email delivery', 'encryption', 'event streaming', 'form design', 'identity federation', 'incident handling',
    'language settings', 'message queues', 'mobile access', 'network filtering', 'notification rules',
    'partner access', 'record matching', 'release management', 'reporting', 'role design', 'sandbox use',
    'scheduled jobs', 'search', 'session handling', 'tagging', 'template design', 'usage analytics',
    'user onboarding', 'version history', 'web hooks', 'workflow design')

# Background text for realistic length. It must never state a price, cap, deadline or availability.
FILLER = {
    'Description of': (
        ('The {c} function forms part of {product} and is described in the user documentation.',
         'Users of {product} can work with {c} through the web interface and the documented tools.',
         'This part explains how {c} is provided within {product}.'),
        ('Its behaviour may differ between browsers, and the documentation lists the supported ones.',
         'Some options are visible only to administrators, who decide how colleagues may use them.',
         'Where the documentation and a marketing page disagree, the documentation is followed.'),
        ('Improvements may be released from time to time, provided the main purpose of {c} is preserved.',
         'Screens and labels may change as the product develops, without removing the core of {c}.',
         'New options for {c} may appear first in a preview, which is offered without any promise.')),
    'Responsibilities for': (
        ('{Customer} will name a contact who understands how {c} is used within the organisation.',
         '{Customer} remains responsible for the accuracy of the information entered when using {c}.',
         'Decisions about who may use {c} rest with {customer}.'),
        ('{Supplier} will keep the documentation for {c} accurate and will correct mistakes that are reported.',
         '{Supplier} will answer reasonable questions about {c} through the usual support channel.',
         'Reports about {c} should describe the steps taken, the result expected and the result seen.'),
        ('Neither party is responsible for faults caused by equipment that it does not control.',
         'Each party will cooperate in good faith when a problem with {c} needs investigation.',
         'Work outside the documented scope of {c} needs a separate written request.')),
    'Security of': (
        ('Information handled through {c} is protected by technical and organisational measures.',
         'Access to {c} is recorded, and the records are reviewed when an incident is suspected.',
         'Staff who maintain {c} are bound by duties of confidence.'),
        ('Credentials must not be shared, and any suspected misuse should be reported without delay.',
         '{Customer} should remove access for people who leave the organisation or change role.',
         'Testing the security of {c} requires consent in writing before it begins.'),
        ('The measures may be updated as threats change, but the overall level of protection will not be lowered.',
         'A summary of the measures that apply to {c} is available in the documentation.',
         'Copies of information made for recovery are given the same protection as the original.')),
    'Changes to': (
        ('Requests to change {c} are recorded, assessed and given a priority.',
         'A change to {c} that affects existing work will be described in the release notes.',
         '{Customer} may suggest changes to {c}, although not every suggestion can be adopted.'),
        ('Before a change is released, it is tested in an environment that is separate from live use.',
         'Where practical, a change is introduced gradually so that problems can be found early.',
         'Urgent corrections may be released first and described afterwards.'),
        ('Settings chosen by {customer} are kept unless the change makes them meaningless.',
         'If a change to {c} causes a fault, the earlier behaviour may be restored while it is studied.',
         'Records of past changes to {c} remain available in the documentation.')),
    'Records of': (
        ('{Supplier} keeps records about {c} so that questions can be answered later.',
         'Activity in {c} is recorded in a form that administrators can review.',
         'The parties will rely on the records of {c} when they investigate a disagreement.'),
        ('The records show who acted, what changed and when it happened.',
         'Entries cannot be edited by ordinary users, and corrections are added as new entries.',
         'Records are arranged so that one organisation cannot see those of another.'),
        ('{Customer} may ask for help in understanding an entry that relates to {c}.',
         'Personal information in the records of {c} is limited to what the purpose requires.',
         'The format of the records may change if the same information remains available.')),
    'Acceptance of': (
        ('{Customer} may try {c} in a test area before relying on it for daily work.',
         'Once {c} has been set up, {customer} will check that it works as documented.',
         'Set-up of {c} is complete when the documented checks succeed.'),
        ('A difference from the documentation should be reported with enough detail to reproduce it.',
         'Minor differences that do not affect ordinary use will not delay acceptance.',
         'If a check fails, the cause will be corrected and the check repeated.'),
        ('Using {c} for live work is treated as acceptance of its set-up.',
         'Acceptance of {c} does not remove the duty to correct faults found later.',
         'Sample information used in the checks should not include real personal details.')),
    'Documentation for': (
        ('Guidance on {c} is published online and may be read by every authorised user.',
         'The guide to {c} describes its purpose, its settings and its known limits.',
         '{Supplier} writes the guide to {c} for readers without specialist knowledge.'),
        ('Copies may be made for internal training, provided that notices of ownership are kept.',
         'Older versions remain available where they still describe a version in use.',
         'Examples in the guide are illustrations and may need to be adapted.'),
        ('Suggestions for improving the guide to {c} are welcome and may be used freely.',
         'If the guide to {c} is unclear, the support team will explain what was intended.',
         'Translations are provided for convenience, and the English text is followed.')),
}
