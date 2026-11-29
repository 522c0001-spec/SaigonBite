PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Customer (
    customerID INTEGER PRIMARY KEY AUTOINCREMENT,
    fullName TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    preferredLanguage TEXT DEFAULT 'en',
    customerType TEXT NOT NULL CHECK (customerType IN ('Local', 'Tourist')),
    mobileNumber TEXT,
    passportNo TEXT,
    nationality TEXT
);

CREATE TABLE IF NOT EXISTS Address (
    addressID INTEGER PRIMARY KEY AUTOINCREMENT,
    customerID INTEGER NOT NULL,
    street TEXT NOT NULL,
    district TEXT NOT NULL,
    city TEXT DEFAULT 'Ho Chi Minh City',
    addressType TEXT DEFAULT 'Home',
    distanceKm REAL NOT NULL DEFAULT 3.0,
    FOREIGN KEY (customerID) REFERENCES Customer(customerID)
);

CREATE TABLE IF NOT EXISTS Hub (
    hubID INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    address TEXT NOT NULL,
    district TEXT NOT NULL,
    maxCapacity INTEGER NOT NULL CHECK (maxCapacity > 0),
    maxDeliveryKm REAL NOT NULL DEFAULT 10.0,
    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Busy', 'Archived'))
);

CREATE TABLE IF NOT EXISTS MenuItem (
    itemID INTEGER PRIMARY KEY AUTOINCREMENT,
    brandName TEXT NOT NULL,
    nameVi TEXT NOT NULL,
    nameEn TEXT NOT NULL,
    price REAL NOT NULL CHECK (price >= 0)
);

CREATE TABLE IF NOT EXISTS HubMenuItem (
    hubID INTEGER NOT NULL,
    itemID INTEGER NOT NULL,
    isAvailable INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (hubID, itemID),
    FOREIGN KEY (hubID) REFERENCES Hub(hubID),
    FOREIGN KEY (itemID) REFERENCES MenuItem(itemID)
);

CREATE TABLE IF NOT EXISTS Voucher (
    code TEXT PRIMARY KEY,
    discountType TEXT NOT NULL CHECK (discountType IN ('Percent', 'Fixed')),
    discountValue REAL NOT NULL,
    validFrom TEXT NOT NULL,
    validTo TEXT NOT NULL,
    minOrderAmount REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Orders (
    orderID INTEGER PRIMARY KEY AUTOINCREMENT,
    customerID INTEGER NOT NULL,
    hubID INTEGER NOT NULL,
    addressID INTEGER NOT NULL,
    voucherCode TEXT,
    orderDateTime TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending Hub Confirmation',
    subtotal REAL NOT NULL DEFAULT 0,
    deliveryFee REAL NOT NULL DEFAULT 0,
    discountAmount REAL NOT NULL DEFAULT 0,
    surcharge REAL NOT NULL DEFAULT 0,
    totalAmount REAL NOT NULL DEFAULT 0,
    distanceKm REAL NOT NULL DEFAULT 0,
    FOREIGN KEY (customerID) REFERENCES Customer(customerID),
    FOREIGN KEY (hubID) REFERENCES Hub(hubID),
    FOREIGN KEY (addressID) REFERENCES Address(addressID),
    FOREIGN KEY (voucherCode) REFERENCES Voucher(code)
);

CREATE TABLE IF NOT EXISTS OrderLine (
    orderLineID INTEGER PRIMARY KEY AUTOINCREMENT,
    orderID INTEGER NOT NULL,
    itemID INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unitPrice REAL NOT NULL,
    note TEXT DEFAULT '',
    FOREIGN KEY (orderID) REFERENCES Orders(orderID),
    FOREIGN KEY (itemID) REFERENCES MenuItem(itemID)
);

CREATE TABLE IF NOT EXISTS Payment (
    paymentID INTEGER PRIMARY KEY AUTOINCREMENT,
    orderID INTEGER NOT NULL,
    method TEXT NOT NULL CHECK (method IN ('Cash', 'Online')),
    amount REAL NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Pending', 'Approved', 'Declined')),
    paidAt TEXT,
    provider TEXT,
    gatewayRef TEXT,
    FOREIGN KEY (orderID) REFERENCES Orders(orderID)
);

CREATE TABLE IF NOT EXISTS OrderStatusLog (
    logID INTEGER PRIMARY KEY AUTOINCREMENT,
    orderID INTEGER NOT NULL,
    changedAt TEXT NOT NULL,
    fromStatus TEXT NOT NULL,
    toStatus TEXT NOT NULL,
    reason TEXT DEFAULT '',
    FOREIGN KEY (orderID) REFERENCES Orders(orderID)
);

CREATE TABLE IF NOT EXISTS Delivery (
    deliveryID INTEGER PRIMARY KEY AUTOINCREMENT,
    orderID INTEGER NOT NULL,
    shipperName TEXT NOT NULL,
    pickupTime TEXT NOT NULL,
    deliveredTime TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('Delivered', 'Failed')),
    failureReason TEXT DEFAULT '',
    FOREIGN KEY (orderID) REFERENCES Orders(orderID)
);

INSERT OR IGNORE INTO Customer (customerID, fullName, email, preferredLanguage, customerType, mobileNumber, passportNo, nationality) VALUES
(1, 'Nguyen Minh Anh', 'minhanh@saigonbite.vn', 'vi', 'Local', '0901234567', NULL, 'Vietnam'),
(2, 'Daniel Carter', 'd.carter@touristmail.com', 'en', 'Tourist', NULL, 'P9981234', 'Australia');

INSERT OR IGNORE INTO Address (addressID, customerID, street, district, city, addressType, distanceKm) VALUES
(1, 1, '19 Nguyen Huu Tho', 'District 7', 'Ho Chi Minh City', 'Home', 2.5),
(2, 2, '141 Nguyen Hue', 'District 1', 'Ho Chi Minh City', 'Hotel', 4.0),
(3, 1, '500 National Highway 1A', 'Binh Chanh', 'Ho Chi Minh City', 'Other', 15.0);

INSERT OR IGNORE INTO Hub (hubID, name, address, district, maxCapacity, maxDeliveryKm, status) VALUES
(1, 'SaigonBite Hub D1', '88 Le Loi', 'District 1', 5, 8.0, 'Active'),
(2, 'SaigonBite Hub D7', '45 Nguyen Van Linh', 'District 7', 10, 10.0, 'Active'),
(3, 'SaigonBite Hub Binh Thanh', '120 Dien Bien Phu', 'Binh Thanh', 8, 9.0, 'Active');

INSERT OR IGNORE INTO MenuItem (itemID, brandName, nameVi, nameEn, price) VALUES
(1, 'Pho 24/7', 'Pho Bo Tai Nam', 'Rare & Brisket Beef Pho', 65000),
(2, 'Banh Mi Street', 'Banh Mi Thit Nuong', 'Grilled Pork Banh Mi', 35000),
(3, 'Com Tam Sai Gon', 'Com Tam Suon Bi Cha', 'Broken Rice with Pork Chop', 55000),
(4, 'Saigon Brew', 'Ca Phe Sua Da', 'Vietnamese Iced Milk Coffee', 29000);

INSERT OR IGNORE INTO HubMenuItem (hubID, itemID, isAvailable) VALUES
(1, 1, 1), (1, 2, 1), (1, 3, 1), (1, 4, 1),
(2, 1, 1), (2, 2, 1), (2, 3, 1), (2, 4, 1),
(3, 1, 1), (3, 3, 1), (3, 4, 1);

INSERT OR IGNORE INTO Voucher (code, discountType, discountValue, validFrom, validTo, minOrderAmount) VALUES
('SAIGON10', 'Percent', 10.0, '2026-01-01', '2026-12-31', 50000),
('WELCOME20K', 'Fixed', 20000.0, '2026-01-01', '2026-12-31', 60000),
('EXPIRED50', 'Percent', 50.0, '2025-01-01', '2025-12-31', 0);

INSERT OR IGNORE INTO Orders (orderID, customerID, hubID, addressID, voucherCode, orderDateTime, status, subtotal, deliveryFee, discountAmount, surcharge, totalAmount, distanceKm) VALUES
(1, 1, 1, 1, 'SAIGON10', '2026-11-28 10:15:00', 'Pending Hub Confirmation', 100000, 22500, 10000, 0, 112500, 2.5),
(2, 2, 1, 2, NULL, '2026-11-28 10:30:00', 'Preparing', 94000, 30000, 0, 0, 124000, 4.0),
(3, 1, 2, 1, 'WELCOME20K', '2026-11-27 12:00:00', 'Delivered', 139000, 22500, 20000, 0, 141500, 2.5);

INSERT OR IGNORE INTO OrderLine (orderLineID, orderID, itemID, quantity, unitPrice, note) VALUES
(1, 1, 1, 1, 65000, 'No onions'),
(2, 1, 2, 1, 35000, ''),
(3, 2, 1, 1, 65000, ''),
(4, 2, 4, 1, 29000, 'Less ice'),
(5, 3, 3, 2, 55000, ''),
(6, 3, 4, 1, 29000, '');

INSERT OR IGNORE INTO Payment (paymentID, orderID, method, amount, status, paidAt, provider, gatewayRef) VALUES
(1, 1, 'Online', 112500, 'Approved', '2026-11-28 10:15:05', 'MockPay', 'TXN-1001'),
(2, 2, 'Cash', 124000, 'Pending', NULL, NULL, NULL),
(3, 3, 'Online', 141500, 'Approved', '2026-11-27 12:00:10', 'MockPay', 'TXN-1002');

INSERT OR IGNORE INTO Delivery (deliveryID, orderID, shipperName, pickupTime, deliveredTime, result, failureReason) VALUES
(1, 3, 'Tran Van Ship', '2026-11-27 12:20:00', '2026-11-27 12:42:00', 'Delivered', '');