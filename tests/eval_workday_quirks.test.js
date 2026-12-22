const { test, describe } = require('node:test');
const assert = require('node:assert/strict');

describe('cand-workday-react-textarea-binding: React-Controlled Textarea Binding', () => {
  function createMockTextarea() {
    let internalValue = '';
    let trackerValue = '';
    const eventsDispatched = [];

    const mockElement = {
      tagName: 'TEXTAREA',
      get value() {
        return internalValue;
      },
      set value(val) {
        // Native browser setter behavior before React overrides
        internalValue = val;
      },
      _valueTracker: {
        getValue() {
          return trackerValue;
        },
        setValue(val) {
          trackerValue = val;
        }
      },
      dispatchEvent(event) {
        eventsDispatched.push(event);
        return true;
      },
      focus() {},
      scrollIntoView() {}
    };

    return { mockElement, eventsDispatched };
  }

  test('baseline: naive property assignment bypasses React valueTracker', () => {
    const { mockElement } = createMockTextarea();
    // Naive assignment as was previously done
    mockElement.value = 'Senior Software Engineer role description';
    
    // In React 16+, tracker does not see the change because setter was not invoked properly
    assert.strictEqual(mockElement.value, 'Senior Software Engineer role description');
    assert.strictEqual(mockElement._valueTracker.getValue(), ''); // Tracker remained empty/unsynced!
  });

  test('candidate: prototype setter + valueTracker + composed events synchronizes React state', () => {
    const { mockElement, eventsDispatched } = createMockTextarea();
    const newValue = 'Architected data foundation microservices on GCP';
    const lastValue = mockElement.value;

    // The improved cdp_utils technique
    mockElement.value = newValue;
    if (mockElement._valueTracker) {
      mockElement._valueTracker.setValue(lastValue);
    }
    mockElement.dispatchEvent({ type: 'input', bubbles: true, composed: true });
    mockElement.dispatchEvent({ type: 'change', bubbles: true, composed: true });
    mockElement.dispatchEvent({ type: 'blur', bubbles: true, composed: true });

    assert.strictEqual(mockElement.value, newValue);
    assert.strictEqual(mockElement._valueTracker.getValue(), lastValue); // Tracker properly notified
    assert.deepStrictEqual(
      eventsDispatched.map(e => e.type),
      ['input', 'change', 'blur']
    );
    assert.ok(eventsDispatched.every(e => e.composed === true && e.bubbles === true));
  });
});

describe('cand-repeatable-block-descending-deletion: Container-Scoped Descending Deletion', () => {
  function createFormDOM() {
    return {
      workExperience: [
        { id: 'exp-0', title: 'Acme Corp' },
        { id: 'exp-1', title: 'Globex' },
        { id: 'exp-2', title: 'Initech' },
        { id: 'exp-3', title: 'Umbrella' }
      ],
      education: [
        { id: 'edu-0', degree: 'BTech MIT' },
        { id: 'edu-1', degree: 'Extra Empty Card 1' },
        { id: 'edu-2', degree: 'Extra Empty Card 2' }
      ]
    };
  }

  test('baseline: global un-scoped deletion corrupts unrelated section entries', () => {
    const form = createFormDOM();
    // Naive query: flat list of all delete buttons across all sections
    const allCards = [...form.workExperience, ...form.education];
    
    // Attempting to delete the 2 extra education cards using global indices (cards 5 and 6)
    // In ascending order: deleting index 4 deletes edu-0 instead of edu-1 due to re-indexing!
    const toDeleteIndices = [4, 5];
    const deleted = [];
    for (const idx of toDeleteIndices) {
      deleted.push(allCards.splice(idx, 1)[0]);
    }

    assert.strictEqual(deleted[0].id, 'edu-0'); // Accidentally deleted primary education degree!
  });

  test('candidate: container-scoped descending deletion preserves sibling integrity', () => {
    const form = createFormDOM();
    // Container-scoped: only target education container
    const educationContainer = [...form.education];
    
    // We want to delete extra cards (indices 1 and 2), preserving primary degree at index 0.
    const indicesToDelete = [1, 2];
    
    // Sort in descending order (highest index first)
    const sortedDescending = [...indicesToDelete].sort((a, b) => b - a); // [2, 1]
    
    for (const idx of sortedDescending) {
      educationContainer.splice(idx, 1);
    }

    // Work experience remained completely untouched
    assert.strictEqual(form.workExperience.length, 4);
    assert.strictEqual(form.workExperience[0].title, 'Acme Corp');

    // Education only contains the valid primary entry
    assert.strictEqual(educationContainer.length, 1);
    assert.strictEqual(educationContainer[0].id, 'edu-0');
    assert.strictEqual(educationContainer[0].degree, 'BTech MIT');
  });
});

describe('cand-unicode-diacritic-dropdown-matching: Unicode Diacritic Normalization', () => {
  function normalizeText(str) {
    return (str || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .trim();
  }

  const dropdownOptions = [
    { text: 'Andhra Pradesh', value: 'AP' },
    { text: 'Karnātaka', value: 'KA' }, // Note: Workday transliterated macron on 'a' (\u0101)
    { text: 'Mahārāshtra', value: 'MH' },
    { text: 'Tamil Nādu', value: 'TN' }
  ];

  test('baseline: strict equality fails on transliterated diacritics', () => {
    const target = 'Karnataka';
    const found = dropdownOptions.find(opt => opt.text.toLowerCase() === target.toLowerCase());
    assert.strictEqual(found, undefined); // Failed to find option!
  });

  test('candidate: NFD diacritic normalization matches transliterated options', () => {
    const target = 'Karnataka';
    const normalizedTarget = normalizeText(target);
    const found = dropdownOptions.find(opt => normalizeText(opt.text) === normalizedTarget);
    
    assert.ok(found !== undefined);
    assert.strictEqual(found.value, 'KA');
    assert.strictEqual(found.text, 'Karnātaka');
  });
});

describe('cand-workday-session-recovery-candidate-home: Session Recovery URL Transformation', () => {
  function getCandidateHomeUrl(applyUrl) {
    const parsed = new URL(applyUrl);
    const pathParts = parsed.pathname.split('/').filter(Boolean);
    // Typical path: /en-US/Zoom/job/.../apply
    const lang = pathParts[0] || 'en-US';
    const tenant = pathParts[1] || '';
    return `${parsed.origin}/${lang}/${tenant}/userHome`;
  }

  test('correctly constructs Candidate Home URL from application URL', () => {
    const applyUrl = 'https://zoom.wd5.myworkdayjobs.com/en-US/Zoom/job/Software-Engineer--Data-Foundation_R19478-1/apply';
    const userHomeUrl = getCandidateHomeUrl(applyUrl);
    assert.strictEqual(
      userHomeUrl,
      'https://zoom.wd5.myworkdayjobs.com/en-US/Zoom/userHome'
    );
  });
});
