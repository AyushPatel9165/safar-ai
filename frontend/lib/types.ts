export type TravelMode = "flights" | "trains" | "buses" | "hotels";

export interface City {
  name: string;
  code: string | null;
}

export interface FlightResult {
  offer_id: string;
  airline: string;
  price: number;
  currency: string;
  approx_inr?: number | null;
  departs: string;
  arrives: string;
  duration: string;
  stops: number;
  expires_at?: string | null;
  seats_available?: number | null;
}

export interface TrainClassInfo {
  price_inr: number;
  availability_status: string;
  seats_available: number;
}

export interface ProviderSearchLink {
  provider: "abhibus" | "redbus" | "irctc" | "google_flights" | "indigo";
  label: string;
  url: string;
  prefilled: boolean;
  note: string;
  copy_text: string;
}

export interface TravelSearchProviderGroup {
  mode: "buses" | "trains" | "flights";
  providers: ProviderSearchLink[];
}

export interface TravelSearchDetails {
  status:
    | "needs_details"
    | "choose_mode"
    | "choose_mode_both"
    | "need_month"
    | "unsupported_mode"
    | "choose_provider"
    | "ready";
  origin: string | null;
  destination: string | null;
  date: string | null;
  date_source?: "user_input" | "session_retained" | null;
  mode: "buses" | "trains" | "flights" | null;
  provider: ProviderSearchLink["provider"] | null;
  missing_fields: string[];
  providers: ProviderSearchLink[];
  providers_group?: TravelSearchProviderGroup[];
  copy_text: string;
}

export interface TrainResult {
  id?: string;
  train_name: string;
  train_no: string;
  origin: string;
  destination: string;
  date: string;
  departs: string;
  arrives: string;
  duration: string;
  travel_class: string;
  price_inr: number | null;
  availability_status?: string;
  seats_available?: number;
  classes?: Record<string, TrainClassInfo>;
  book_url?: string;
  search_links?: ProviderSearchLink[];
}

export interface BusResult {
  id?: string;
  operator: string;
  origin: string;
  destination: string;
  date: string;
  departs: string;
  arrives: string;
  duration: string;
  bus_type: string;
  price_inr: number;
  seats_left?: number;
  boarding_point?: string;
  book_url?: string;
  search_url?: string;
  search_links?: ProviderSearchLink[];
}

export interface HotelResult {
  id?: string;
  name: string;
  city: string;
  area: string;
  stars: number;
  price_per_night_inr: number;
  total_price_inr?: number;
  nights?: number;
  rating: number;
  amenities: string[];
  free_cancellation: boolean;
  rooms_left?: number;
  book_url: string;
}

export interface ChatResultItem {
  mode: TravelMode;
  offer_id?: string;
  id?: string;
  airline?: string;
  train_name?: string;
  train_no?: string;
  operator?: string;
  name?: string;
  city?: string;
  area?: string;
  stars?: number;
  rating?: number;
  nights?: number;
  free_cancellation?: boolean;
  amenities?: string[];
  price_per_night_inr?: number;
  total_price_inr?: number;
  rooms_left?: number;
  departs?: string;
  arrives?: string;
  duration?: string;
  stops?: number;
  expires_at?: string | null;
  seats_available?: number | null;
  approx_inr?: number | null;
  travel_class?: string;
  availability_status?: string;
  classes?: Record<string, TrainClassInfo>;
  bus_type?: string;
  seats_left?: number;
  boarding_point?: string;
  price?: number;
  currency?: string;
  price_inr?: number | null;
  book_url?: string;
  search_url?: string;
  search_links?: ProviderSearchLink[];
}

export interface ChatResponse {
  answer: string;
  tools_used: string[];
  results: ChatResultItem[];
  travel_search?: TravelSearchDetails | null;
}

export interface BookingRecord {
  booking_id: string;
  order_id?: string;
  type: "flight" | "hotel";
  offer_id?: string;
  hotel_id?: string;
  hotel_name?: string;
  city?: string;
  check_in?: string;
  check_out?: string;
  nights?: number;
  guests?: number;
  total_amount?: string | number;
  total_price_inr?: number;
  currency?: string;
  status: string;
  created_at: string;
}
