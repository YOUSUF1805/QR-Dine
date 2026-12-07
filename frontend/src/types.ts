export interface VariantOption {
  name: string;
  price_delta: number;
}

export interface ModifierOption {
  name: string;
  price_delta: number;
}

export interface MenuItem {
  id: number;
  name: string;
  description: string;
  category: string;
  price: number;
  tax_rate: number;
  is_available: boolean;
  station: "kitchen" | "bar";
  diet_type: "VEG" | "NON_VEG" | "EGG" | "VEGAN";
  variants: VariantOption[];
  modifiers: ModifierOption[];
}

export interface DiningTable {
  id: number;
  number: number;
  label: string;
  qr_token: string;
  status: "AVAILABLE" | "OCCUPIED";
  qr_url?: string;
  qr_image_url?: string;
}

export interface Staff {
  id: number;
  name: string;
  username: string;
  role: "SERVER" | "KITCHEN" | "BAR" | "MANAGER";
  is_on_shift: boolean;
}

export interface CartItem {
  id: number;
  item_id: number;
  item_name: string;
  diet_type: string;
  station: string;
  device_id: string;
  device_label: string;
  qty: number;
  variant_name: string | null;
  selected_modifiers: string[];
  notes: string;
  unit_price: number;
}

export interface OrderItem {
  id: number;
  item_id: number;
  item_name: string;
  station: "kitchen" | "bar";
  qty: number;
  price_at_order: number;
  tax_rate_at_order: number;
  variant_name: string | null;
  selected_modifiers: string[];
  notes: string;
  status: "PLACED" | "PREPARING" | "READY" | "SERVED" | "REJECTED";
  rejection_reason: string | null;
}

export interface Order {
  id: number;
  session_id: number;
  order_number: number;
  status: string;
  placed_by_device: string;
  placed_at: string;
  items: OrderItem[];
}

export interface Bill {
  id: number;
  session_id: number;
  bill_number: string;
  subtotal: number;
  cgst: number;
  sgst: number;
  service_charge_rate: number;
  service_charge: number;
  service_charge_waived: boolean;
  discount: number;
  discount_reason: string | null;
  total: number;
  payment_status: "UNPAID" | "PAID";
  payment_mode: string | null;
  payment_ref: string | null;
  upi_uri: string;
  printed_at: string | null;
  paid_at: string | null;
}

export interface TableSession {
  id: number;
  table_id: number;
  table_number: number;
  people_count: number;
  confirmed_people_count: number | null;
  server_id: number | null;
  server_name: string | null;
  status: string;
  service_charge_waived: boolean;
  opened_at: string;
  confirmed_at: string | null;
  last_activity_at: string;
  closed_at: string | null;
  devices_count: number;
  cart_items: CartItem[];
  orders: Order[];
  bill: Bill | null;
}

export interface ServicePing {
  id: number;
  session_id: number;
  table_number: number;
  kind: "WATER" | "CUTLERY" | "CALL_SERVER";
  resolved: boolean;
  created_at: string;
}

export interface KitchenQueueOrder {
  order_id: number;
  order_number: number;
  session_id: number;
  table_number: number;
  server_name: string | null;
  status: string;
  placed_at: string;
  items: Array<{
    id: number;
    item_id: number;
    item_name: string;
    station: "kitchen" | "bar";
    qty: number;
    variant_name: string | null;
    selected_modifiers: string[];
    notes: string;
    status: "PLACED" | "PREPARING" | "READY" | "SERVED" | "REJECTED";
    rejection_reason: string | null;
  }>;
}

export interface PrintJob {
  id: number;
  type: "BILL" | "KOT";
  session_id: number | null;
  order_id: number | null;
  printer_id: number;
  printer_name: string;
  paper_width: number;
  payload: string;
  status: "QUEUED" | "PRINTED" | "FAILED";
  is_reprint: boolean;
  attempts: number;
  error_message: string | null;
  created_at: string;
  printed_at: string | null;
}

export interface AuditLogEntry {
  id: number;
  entity: string;
  entity_id: number;
  action: string;
  old_status: string | null;
  new_status: string | null;
  actor: string;
  details: string | null;
  timestamp: string;
}
