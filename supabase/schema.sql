-- Run this once in the Supabase SQL Editor.
create table if not exists public.bot_conversations (
  telegram_user_id bigint primary key,
  messages jsonb not null default '[]'::jsonb,
  requests_today integer not null default 0,
  usage_date date,
  updated_at timestamptz not null default now()
);

alter table public.bot_conversations enable row level security;

-- Access is performed only by the server using the service-role key.
-- Never expose SUPABASE_SERVICE_ROLE_KEY in client-side code.
create or replace function public.touch_bot_conversation_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists bot_conversations_updated_at on public.bot_conversations;
create trigger bot_conversations_updated_at
before update on public.bot_conversations
for each row execute procedure public.touch_bot_conversation_updated_at();
