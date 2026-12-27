INSERT INTO technicians VALUES (1, 'Ravi'), (2, 'Sunita'), (3, 'Imran');

INSERT INTO customers (id, name, phone, language) VALUES
    (1,  'Asha Patil',     '+910000000001', 'en'),
    (2,  'Vikram Shah',    '+910000000002', 'en'),
    (3,  'Neha Kulkarni',  '+910000000003', 'en'),
    (4,  'Rahul Mehta',    '+910000000004', 'en'),
    (5,  'Farah Khan',     '+910000000005', 'en'),
    (6,  'Suresh Nair',    '+910000000006', 'en'),
    (7,  'Priya Deshmukh', '+910000000007', 'en'),
    (8,  'Arjun Rao',      '+910000000008', 'en'),
    (9,  'Meena Sharma',   '+910000000009', 'hi'),
    (10, 'Kabir Joshi',    '+910000000010', 'en'),
    (11, 'Divya Iyer',     '+910000000011', 'en'),
    (12, 'Mohan Gupta',    '+910000000012', 'hi'),
    (13, 'Sara Thomas',    '+910000000013', 'en'),
    (14, 'Imtiaz Ansari',  '+910000000014', 'hi');

INSERT INTO visits (id, customer_id, appliance) VALUES
    (1, 1, 'fridge'), (2, 2, 'AC'), (3, 3, 'washing machine'), (4, 4, 'microwave'), (5, 5, 'washing machine'),
    (6, 6, 'fridge'), (7, 7, 'AC'), (8, 8, 'geyser'), (9, 9, 'fridge'), (10, 10, 'microwave');

-- 09-11 is full on purpose, case 5 is about to be disappointed
INSERT INTO schedule (visit_id, technician_id, visit_date, slot, reason) VALUES
    (1,  1, %(tomorrow)s, '09-11', 'Original booking'),
    (2,  2, %(tomorrow)s, '09-11', 'Original booking'),
    (6,  3, %(tomorrow)s, '09-11', 'Original booking'),
    (3,  1, %(tomorrow)s, '11-13', 'Original booking'),
    (4,  2, %(tomorrow)s, '11-13', 'Original booking'),
    (7,  3, %(tomorrow)s, '11-13', 'Original booking'),
    (9,  1, %(tomorrow)s, '14-16', 'Original booking'),
    (10, 2, %(tomorrow)s, '14-16', 'Original booking'),
    (5,  1, %(tomorrow)s, '16-18', 'Original booking'),
    (8,  2, %(tomorrow)s, '16-18', 'Original booking');

INSERT INTO waiting_list (id, customer_id, appliance, problem, landmark, preferred_slot) VALUES
    (1, 11, 'AC', 'Not cooling', 'near Orion Mall', '14-16'),
    (2, 12, 'fridge', 'Water leaking', 'opposite Ram Mandir', '14-16'),
    (3, 13, 'geyser', 'Not heating', 'behind City Hospital', '09-11'),
    (4, 14, 'washing machine', 'Drum not spinning', 'near Metro Gate 2', NULL);
