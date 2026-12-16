INSERT INTO customers VALUES
 ('C01','Mira Sen','mira@example.invalid'),
 ('C02','Arun Das','arun@example.invalid'),
 ('C03','Nisha Roy','nisha@example.invalid'),
 ('C04','Dev Rao','dev@example.invalid');

INSERT INTO orders(id,customer_id,placed_on,status) VALUES
 ('R-1001','C01','2026-03-01','delivered'),
 ('R-1002','C02','2026-03-03','delivered'),
 ('R-1003','C03','2026-03-05','cancelled'),
 ('R-1004','C01','2026-03-07','shipped'),
 ('R-1005','C04','2026-03-08','processing'),
 ('R-1006','C02','2026-03-09','processing');

INSERT INTO order_items VALUES
 ('R-1001','BT01','Steel bottle · 750 ml',2,64900),
 ('R-1001','BG03','Canvas tote',1,39900),
 ('R-1002','LP02','USB desk lamp',1,129950),
 ('R-1003','BG03','Canvas tote',1,39900),
 ('R-1004','JR11','Dotted notebook',3,24900),
 ('R-1005','ST04','Laptop stand',1,189900),
 ('R-1005','CB02','USB-C cable',2,29900),
 ('R-1006','BT01','Steel bottle · 750 ml',1,64900),
 ('R-1006','JR11','Dotted notebook',1,24900);

INSERT INTO support_tickets VALUES
 ('T01','R-1002','Lamp arrived with a cracked base','open'),
 ('T02','R-1003','Cancellation confirmation requested','closed'),
 ('T03','R-1004','Tracking has not updated','open');
