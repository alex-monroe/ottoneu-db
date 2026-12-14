export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[]

export type Database = {
  // Allows to automatically instantiate createClient with right options
  // instead of createClient<Database, { PostgrestVersion: 'XX' }>(URL, KEY)
  __InternalSupabase: {
    PostgrestVersion: "14.1"
  }
  public: {
    Tables: {
      league_calendar: {
        Row: {
          arb_end: string | null
          arb_start: string | null
          auction_date: string | null
          keeper_deadline: string | null
          last_auction_date: string | null
          league_id: number
          raw: Json | null
          regular_season_start: string | null
          scraped_at: string
          season: number
          season_start: string | null
          trade_deadline: string | null
        }
        Insert: {
          arb_end?: string | null
          arb_start?: string | null
          auction_date?: string | null
          keeper_deadline?: string | null
          last_auction_date?: string | null
          league_id: number
          raw?: Json | null
          regular_season_start?: string | null
          scraped_at?: string
          season: number
          season_start?: string | null
          trade_deadline?: string | null
        }
        Update: {
          arb_end?: string | null
          arb_start?: string | null
          auction_date?: string | null
          keeper_deadline?: string | null
          last_auction_date?: string | null
          league_id?: number
          raw?: Json | null
          regular_season_start?: string | null
          scraped_at?: string
          season?: number
          season_start?: string | null
          trade_deadline?: string | null
        }
        Relationships: []
      }
      arbitration_allocation_details: {
        Row: {
          allocating_team_name: string
          amount: number
          id: string
          league_id: number
          ottoneu_id: number
          owner_team_name: string | null
          player_name: string
          scraped_at: string
          season: number
        }
        Insert: {
          allocating_team_name: string
          amount: number
          id?: string
          league_id: number
          ottoneu_id: number
          owner_team_name?: string | null
          player_name: string
          scraped_at?: string
          season: number
        }
        Update: {
          allocating_team_name?: string
          amount?: number
          id?: string
          league_id?: number
          ottoneu_id?: number
          owner_team_name?: string | null
          player_name?: string
          scraped_at?: string
          season?: number
        }
        Relationships: []
      }
      arbitration_plan_allocations: {
        Row: {
          amount: number
          id: string
          plan_id: string
          player_id: string
        }
        Insert: {
          amount?: number
          id?: string
          plan_id: string
          player_id: string
        }
        Update: {
          amount?: number
          id?: string
          plan_id?: string
          player_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "arbitration_plan_allocations_plan_id_fkey"
            columns: ["plan_id"]
            isOneToOne: false
            referencedRelation: "arbitration_plans"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "arbitration_plan_allocations_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      arbitration_plans: {
        Row: {
          created_at: string
          id: string
          league_id: number
          name: string
          notes: string | null
          updated_at: string
          user_id: string
        }
        Insert: {
          created_at?: string
          id?: string
          league_id: number
          name: string
          notes?: string | null
          updated_at?: string
          user_id: string
        }
        Update: {
          created_at?: string
          id?: string
          league_id?: number
          name?: string
          notes?: string | null
          updated_at?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "arbitration_plans_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      arbitration_progress: {
        Row: {
          current_salary: number | null
          id: string
          league_id: number
          new_salary: number | null
          ottoneu_id: number | null
          player_name: string
          raise_amount: number
          scraped_at: string
          season: number
          team_name: string | null
        }
        Insert: {
          current_salary?: number | null
          id?: string
          league_id: number
          new_salary?: number | null
          ottoneu_id?: number | null
          player_name: string
          raise_amount?: number
          scraped_at?: string
          season: number
          team_name?: string | null
        }
        Update: {
          current_salary?: number | null
          id?: string
          league_id?: number
          new_salary?: number | null
          ottoneu_id?: number | null
          player_name?: string
          raise_amount?: number
          scraped_at?: string
          season?: number
          team_name?: string | null
        }
        Relationships: []
      }
      arbitration_progress_teams: {
        Row: {
          id: string
          is_complete: boolean
          league_id: number
          scraped_at: string
          season: number
          team_name: string
        }
        Insert: {
          id?: string
          is_complete?: boolean
          league_id: number
          scraped_at?: string
          season: number
          team_name: string
        }
        Update: {
          id?: string
          is_complete?: boolean
          league_id?: number
          scraped_at?: string
          season?: number
          team_name?: string
        }
        Relationships: []
      }
      backtest_results: {
        Row: {
          bias: number | null
          created_at: string
          id: string
          mae: number | null
          model_id: string
          player_count: number | null
          position: string | null
          r_squared: number | null
          rmse: number | null
          season: number
        }
        Insert: {
          bias?: number | null
          created_at?: string
          id?: string
          mae?: number | null
          model_id: string
          player_count?: number | null
          position?: string | null
          r_squared?: number | null
          rmse?: number | null
          season: number
        }
        Update: {
          bias?: number | null
          created_at?: string
          id?: string
          mae?: number | null
          model_id?: string
          player_count?: number | null
          position?: string | null
          r_squared?: number | null
          rmse?: number | null
          season?: number
        }
        Relationships: [
          {
            foreignKeyName: "backtest_results_model_id_fkey"
            columns: ["model_id"]
            isOneToOne: false
            referencedRelation: "projection_models"
            referencedColumns: ["id"]
          },
        ]
      }
      depth_charts: {
        Row: {
          created_at: string
          id: string
          player_id: string
          position: string | null
          season: number
          scraped_at: string
          depth_team: number
          team: string | null
          updated_at: string
          week: number
        }
        Insert: {
          created_at?: string
          id?: string
          player_id: string
          position?: string | null
          season: number
          scraped_at?: string
          depth_team: number
          team?: string | null
          updated_at?: string
          week?: number
        }
        Update: {
          created_at?: string
          id?: string
          player_id?: string
          position?: string | null
          season?: number
          scraped_at?: string
          depth_team?: number
          team?: string | null
          updated_at?: string
          week?: number
        }
        Relationships: [
          {
            foreignKeyName: "depth_charts_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: true
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      discord_posts: {
        Row: {
          discord_message_id: string | null
          league_id: number
          post_key: string
          post_type: string
          posted_at: string
        }
        Insert: {
          discord_message_id?: string | null
          league_id: number
          post_key: string
          post_type: string
          posted_at?: string
        }
        Update: {
          discord_message_id?: string | null
          league_id?: number
          post_key?: string
          post_type?: string
          posted_at?: string
        }
        Relationships: []
      }
      draft_capital: {
        Row: {
          created_at: string
          id: string
          overall_pick: number
          player_id: string
          round: number
          season_drafted: number
          updated_at: string
        }
        Insert: {
          created_at?: string
          id?: string
          overall_pick: number
          player_id: string
          round: number
          season_drafted: number
          updated_at?: string
        }
        Update: {
          created_at?: string
          id?: string
          overall_pick?: number
          player_id?: string
          round?: number
          season_drafted?: number
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "draft_capital_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: true
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      draft_sharks_values: {
        Row: {
          ds_auction_value: number | null
          id: string
          market_auction_value: number | null
          player_id: string
          scraped_at: string
          season: number
        }
        Insert: {
          ds_auction_value?: number | null
          id?: string
          market_auction_value?: number | null
          player_id: string
          scraped_at?: string
          season: number
        }
        Update: {
          ds_auction_value?: number | null
          id?: string
          market_auction_value?: number | null
          player_id?: string
          scraped_at?: string
          season?: number
        }
        Relationships: [
          {
            foreignKeyName: "draft_sharks_values_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      fa_auction_results: {
        Row: {
          auction_id: number
          bids: Json
          ended_at_local: string
          is_college: boolean
          league_id: number
          nfl_team: string | null
          ottoneu_id: number
          player_id: string | null
          player_key: string
          player_name: string
          position: string | null
          salary: number | null
          scraped_at: string
          started_by_team_name: string | null
          winner_team_id: number | null
          winner_team_name: string | null
        }
        Insert: {
          auction_id: number
          bids?: Json
          ended_at_local: string
          is_college?: boolean
          league_id: number
          nfl_team?: string | null
          ottoneu_id: number
          player_id?: string | null
          player_key: string
          player_name: string
          position?: string | null
          salary?: number | null
          scraped_at?: string
          started_by_team_name?: string | null
          winner_team_id?: number | null
          winner_team_name?: string | null
        }
        Update: {
          auction_id?: number
          bids?: Json
          ended_at_local?: string
          is_college?: boolean
          league_id?: number
          nfl_team?: string | null
          ottoneu_id?: number
          player_id?: string | null
          player_key?: string
          player_name?: string
          position?: string | null
          salary?: number | null
          scraped_at?: string
          started_by_team_name?: string | null
          winner_team_id?: number | null
          winner_team_name?: string | null
        }
        Relationships: [
          {
            foreignKeyName: "fa_auction_results_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      fa_market: {
        Row: {
          cut_at_local: string | null
          ends_at: string
          first_seen_at: string
          id: number
          injury_status: string | null
          is_college: boolean
          kind: string
          league_id: number
          market_id: number | null
          min_bid: number | null
          nfl_team: string | null
          ottoneu_id: number
          player_id: string | null
          player_key: string
          player_name: string
          position: string | null
          salary: number | null
          scraped_at: string
        }
        Insert: {
          cut_at_local?: string | null
          ends_at: string
          first_seen_at?: string
          id?: number
          injury_status?: string | null
          is_college?: boolean
          kind: string
          league_id: number
          market_id?: number | null
          min_bid?: number | null
          nfl_team?: string | null
          ottoneu_id: number
          player_id?: string | null
          player_key: string
          player_name: string
          position?: string | null
          salary?: number | null
          scraped_at?: string
        }
        Update: {
          cut_at_local?: string | null
          ends_at?: string
          first_seen_at?: string
          id?: number
          injury_status?: string | null
          is_college?: boolean
          kind?: string
          league_id?: number
          market_id?: number | null
          min_bid?: number | null
          nfl_team?: string | null
          ottoneu_id?: number
          player_id?: string | null
          player_key?: string
          player_name?: string
          position?: string | null
          salary?: number | null
          scraped_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "fa_market_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      keeper_outlook: {
        Row: {
          as_of_week: number
          career_games: number
          draft_bucket: string
          fit_through: number
          id: number
          mean_value: number
          model_version: string
          own_weight: number
          p10: number
          p50: number
          p90: number
          player_id: string
          position: string
          season: number
          updated_at: string
          value_quantiles: number[]
          value_season: number
          years_in_league: number
        }
        Insert: {
          as_of_week: number
          career_games: number
          draft_bucket: string
          fit_through: number
          id?: number
          mean_value: number
          model_version: string
          own_weight: number
          p10: number
          p50: number
          p90: number
          player_id: string
          position: string
          season: number
          updated_at?: string
          value_quantiles: number[]
          value_season: number
          years_in_league: number
        }
        Update: {
          as_of_week?: number
          career_games?: number
          draft_bucket?: string
          fit_through?: number
          id?: number
          mean_value?: number
          model_version?: string
          own_weight?: number
          p10?: number
          p50?: number
          p90?: number
          player_id?: string
          position?: string
          season?: number
          updated_at?: string
          value_quantiles?: number[]
          value_season?: number
          years_in_league?: number
        }
        Relationships: [
          {
            foreignKeyName: "keeper_outlook_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      league_matchups: {
        Row: {
          away_score: number | null
          away_team_id: number
          away_team_name: string
          created_at: string
          ends_on: string | null
          game_id: number
          game_type: string
          home_score: number | null
          home_team_id: number
          home_team_name: string
          id: string
          league_id: number
          scraped_at: string
          season: number
          starts_on: string | null
          status: string
          status_label: string | null
          updated_at: string
          week: number
        }
        Insert: {
          away_score?: number | null
          away_team_id: number
          away_team_name: string
          created_at?: string
          ends_on?: string | null
          game_id: number
          game_type?: string
          home_score?: number | null
          home_team_id: number
          home_team_name: string
          id?: string
          league_id: number
          scraped_at?: string
          season: number
          starts_on?: string | null
          status?: string
          status_label?: string | null
          updated_at?: string
          week: number
        }
        Update: {
          away_score?: number | null
          away_team_id?: number
          away_team_name?: string
          created_at?: string
          ends_on?: string | null
          game_id?: number
          game_type?: string
          home_score?: number | null
          home_team_id?: number
          home_team_name?: string
          id?: string
          league_id?: number
          scraped_at?: string
          season?: number
          starts_on?: string | null
          status?: string
          status_label?: string | null
          updated_at?: string
          week?: number
        }
        Relationships: []
      }
      league_prices: {
        Row: {
          created_at: string
          id: string
          league_id: number
          player_id: string
          price: number
          team_name: string | null
          updated_at: string
        }
        Insert: {
          created_at?: string
          id?: string
          league_id: number
          player_id: string
          price?: number
          team_name?: string | null
          updated_at?: string
        }
        Update: {
          created_at?: string
          id?: string
          league_id?: number
          player_id?: string
          price?: number
          team_name?: string | null
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "league_prices_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      live_worm_state: {
        Row: {
          dispatched_at: string | null
          failing_since: string | null
          heartbeat_at: string | null
          id: number
          next_kickoff: string | null
          updated_at: string
        }
        Insert: {
          dispatched_at?: string | null
          failing_since?: string | null
          heartbeat_at?: string | null
          id?: number
          next_kickoff?: string | null
          updated_at?: string
        }
        Update: {
          dispatched_at?: string | null
          failing_since?: string | null
          heartbeat_at?: string | null
          id?: number
          next_kickoff?: string | null
          updated_at?: string
        }
        Relationships: []
      }
      matchup_lineups: {
        Row: {
          created_at: string
          game_id: number
          game_info: string | null
          game_state: string
          id: string
          injury_status: string | null
          is_starter: boolean
          league_id: number
          nfl_team: string | null
          ottoneu_id: number
          player_id: string | null
          player_name: string
          points: number | null
          position: string | null
          scraped_at: string
          season: number
          side: string
          slot: string
          slot_number: number
          stat_line: string | null
          team_id: number
          team_name: string
          week: number
        }
        Insert: {
          created_at?: string
          game_id: number
          game_info?: string | null
          game_state?: string
          id?: string
          injury_status?: string | null
          is_starter: boolean
          league_id: number
          nfl_team?: string | null
          ottoneu_id: number
          player_id?: string | null
          player_name: string
          points?: number | null
          position?: string | null
          scraped_at?: string
          season: number
          side: string
          slot: string
          slot_number?: number
          stat_line?: string | null
          team_id: number
          team_name: string
          week: number
        }
        Update: {
          created_at?: string
          game_id?: number
          game_info?: string | null
          game_state?: string
          id?: string
          injury_status?: string | null
          is_starter?: boolean
          league_id?: number
          nfl_team?: string | null
          ottoneu_id?: number
          player_id?: string | null
          player_name?: string
          points?: number | null
          position?: string | null
          scraped_at?: string
          season?: number
          side?: string
          slot?: string
          slot_number?: number
          stat_line?: string | null
          team_id?: number
          team_name?: string
          week?: number
        }
        Relationships: [
          {
            foreignKeyName: "matchup_lineups_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      matchup_score_snapshots: {
        Row: {
          away_points: number
          created_at: string
          game_id: number
          home_points: number
          id: string
          league_id: number
          scraped_at: string
          season: number
          week: number
        }
        Insert: {
          away_points: number
          created_at?: string
          game_id: number
          home_points: number
          id?: string
          league_id: number
          scraped_at: string
          season: number
          week: number
        }
        Update: {
          away_points?: number
          created_at?: string
          game_id?: number
          home_points?: number
          id?: string
          league_id?: number
          scraped_at?: string
          season?: number
          week?: number
        }
        Relationships: []
      }
      matchup_score_plays: {
        Row: {
          away_points: number
          away_progress: number | null
          away_proj_remaining: number | null
          created_at: string
          game_id: number
          home_points: number
          home_progress: number | null
          home_proj_remaining: number | null
          home_win_prob: number | null
          id: string
          league_id: number
          note: string | null
          play_at: string
          season: number
          seq: number
          source: string | null
          week: number
        }
        Insert: {
          away_points: number
          away_progress?: number | null
          away_proj_remaining?: number | null
          created_at?: string
          game_id: number
          home_points: number
          home_progress?: number | null
          home_proj_remaining?: number | null
          home_win_prob?: number | null
          id?: string
          league_id: number
          note?: string | null
          play_at: string
          season: number
          seq: number
          source?: string | null
          week: number
        }
        Update: {
          away_points?: number
          away_progress?: number | null
          away_proj_remaining?: number | null
          created_at?: string
          game_id?: number
          home_points?: number
          home_progress?: number | null
          home_proj_remaining?: number | null
          home_win_prob?: number | null
          id?: string
          league_id?: number
          note?: string | null
          play_at?: string
          season?: number
          seq?: number
          source?: string | null
          week?: number
        }
        Relationships: []
      }
      model_projections: {
        Row: {
          created_at: string
          feature_values: Json | null
          id: string
          model_id: string
          player_id: string
          projected_games: number | null
          projected_ppg: number
          season: number
        }
        Insert: {
          created_at?: string
          feature_values?: Json | null
          id?: string
          model_id: string
          player_id: string
          projected_games?: number | null
          projected_ppg: number
          season: number
        }
        Update: {
          created_at?: string
          feature_values?: Json | null
          id?: string
          model_id?: string
          player_id?: string
          projected_games?: number | null
          projected_ppg?: number
          season?: number
        }
        Relationships: [
          {
            foreignKeyName: "model_projections_model_id_fkey"
            columns: ["model_id"]
            isOneToOne: false
            referencedRelation: "projection_models"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "model_projections_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      nfl_games: {
        Row: {
          away_score: number | null
          away_team: string
          created_at: string
          game_id: string
          game_type: string
          gameday: string | null
          gametime: string | null
          home_score: number | null
          home_team: string
          id: string
          roof: string | null
          season: number
          spread_line: number | null
          stadium: string | null
          total_line: number | null
          updated_at: string
          week: number
          weekday: string | null
        }
        Insert: {
          away_score?: number | null
          away_team: string
          created_at?: string
          game_id: string
          game_type: string
          gameday?: string | null
          gametime?: string | null
          home_score?: number | null
          home_team: string
          id?: string
          roof?: string | null
          season: number
          spread_line?: number | null
          stadium?: string | null
          total_line?: number | null
          updated_at?: string
          week: number
          weekday?: string | null
        }
        Update: {
          away_score?: number | null
          away_team?: string
          created_at?: string
          game_id?: string
          game_type?: string
          gameday?: string | null
          gametime?: string | null
          home_score?: number | null
          home_team?: string
          id?: string
          roof?: string | null
          season?: number
          spread_line?: number | null
          stadium?: string | null
          total_line?: number | null
          updated_at?: string
          week?: number
          weekday?: string | null
        }
        Relationships: []
      }
      nfl_live_games: {
        Row: {
          away_team: string
          elapsed_seconds: number
          espn_event: string | null
          finished: boolean
          game_id: string
          home_team: string
          kickoff: string | null
          last_play_at: string | null
          length_seconds: number
          season: number
          source: string | null
          state: string
          updated_at: string
          week: number
        }
        Insert: {
          away_team: string
          elapsed_seconds?: number
          espn_event?: string | null
          finished?: boolean
          game_id: string
          home_team: string
          kickoff?: string | null
          last_play_at?: string | null
          length_seconds?: number
          season: number
          source?: string | null
          state: string
          updated_at?: string
          week: number
        }
        Update: {
          away_team?: string
          elapsed_seconds?: number
          espn_event?: string | null
          finished?: boolean
          game_id?: string
          home_team?: string
          kickoff?: string | null
          last_play_at?: string | null
          length_seconds?: number
          season?: number
          source?: string | null
          state?: string
          updated_at?: string
          week?: number
        }
        Relationships: []
      }
      nfl_live_players: {
        Row: {
          espn_id: string | null
          full_name: string
          gsis_id: string
          position: string | null
          season: number
          team: string | null
          updated_at: string
        }
        Insert: {
          espn_id?: string | null
          full_name: string
          gsis_id: string
          position?: string | null
          season: number
          team?: string | null
          updated_at?: string
        }
        Update: {
          espn_id?: string | null
          full_name?: string
          gsis_id?: string
          position?: string | null
          season?: number
          team?: string | null
          updated_at?: string
        }
        Relationships: []
      }
      nfl_live_plays: {
        Row: {
          elapsed_seconds: number | null
          game_id: string
          id: number
          play_at: string
          play_id: number
          season: number
          source: string
          stats: Json | null
          week: number
        }
        Insert: {
          elapsed_seconds?: number | null
          game_id: string
          id?: number
          play_at: string
          play_id: number
          season: number
          source: string
          stats?: Json | null
          week: number
        }
        Update: {
          elapsed_seconds?: number | null
          game_id?: string
          id?: number
          play_at?: string
          play_id?: number
          season?: number
          source?: string
          stats?: Json | null
          week?: number
        }
        Relationships: []
      }
      nfl_stats: {
        Row: {
          air_yards_share: number | null
          completions: number | null
          created_at: string
          defense_snaps: number | null
          fg_att: number | null
          fg_made_0_39: number | null
          fg_made_40_49: number | null
          fg_made_50_plus: number | null
          fg_missed: number | null
          fumbles_lost: number | null
          games_played: number | null
          id: string
          interceptions: number | null
          offense_snaps: number | null
          passing_air_yards: number | null
          passing_attempts: number | null
          passing_epa: number | null
          passing_first_downs: number | null
          passing_tds: number | null
          passing_yards: number | null
          passing_yards_after_catch: number | null
          pat_att: number | null
          pat_made: number | null
          pat_missed: number | null
          player_id: string
          ppg: number | null
          racr: number | null
          receiving_air_yards: number | null
          receiving_epa: number | null
          receiving_first_downs: number | null
          receiving_tds: number | null
          receiving_yards: number | null
          receiving_yards_after_catch: number | null
          recent_team: string | null
          receptions: number | null
          rushing_attempts: number | null
          rushing_epa: number | null
          rushing_first_downs: number | null
          rushing_tds: number | null
          rushing_yards: number | null
          sack_yards_lost: number | null
          sacks_suffered: number | null
          season: number
          st_snaps: number | null
          target_share: number | null
          targets: number | null
          total_points: number | null
          total_snaps: number | null
          two_point_pass: number | null
          two_point_rush_rec: number | null
          updated_at: string
          wopr: number | null
        }
        Insert: {
          air_yards_share?: number | null
          completions?: number | null
          created_at?: string
          defense_snaps?: number | null
          fg_att?: number | null
          fg_made_0_39?: number | null
          fg_made_40_49?: number | null
          fg_made_50_plus?: number | null
          fg_missed?: number | null
          fumbles_lost?: number | null
          games_played?: number | null
          id?: string
          interceptions?: number | null
          offense_snaps?: number | null
          passing_air_yards?: number | null
          passing_attempts?: number | null
          passing_epa?: number | null
          passing_first_downs?: number | null
          passing_tds?: number | null
          passing_yards?: number | null
          passing_yards_after_catch?: number | null
          pat_att?: number | null
          pat_made?: number | null
          pat_missed?: number | null
          player_id: string
          ppg?: number | null
          racr?: number | null
          receiving_air_yards?: number | null
          receiving_epa?: number | null
          receiving_first_downs?: number | null
          receiving_tds?: number | null
          receiving_yards?: number | null
          receiving_yards_after_catch?: number | null
          recent_team?: string | null
          receptions?: number | null
          rushing_attempts?: number | null
          rushing_epa?: number | null
          rushing_first_downs?: number | null
          rushing_tds?: number | null
          rushing_yards?: number | null
          sack_yards_lost?: number | null
          sacks_suffered?: number | null
          season: number
          st_snaps?: number | null
          target_share?: number | null
          targets?: number | null
          total_points?: number | null
          total_snaps?: number | null
          two_point_pass?: number | null
          two_point_rush_rec?: number | null
          updated_at?: string
          wopr?: number | null
        }
        Update: {
          air_yards_share?: number | null
          completions?: number | null
          created_at?: string
          defense_snaps?: number | null
          fg_att?: number | null
          fg_made_0_39?: number | null
          fg_made_40_49?: number | null
          fg_made_50_plus?: number | null
          fg_missed?: number | null
          fumbles_lost?: number | null
          games_played?: number | null
          id?: string
          interceptions?: number | null
          offense_snaps?: number | null
          passing_air_yards?: number | null
          passing_attempts?: number | null
          passing_epa?: number | null
          passing_first_downs?: number | null
          passing_tds?: number | null
          passing_yards?: number | null
          passing_yards_after_catch?: number | null
          pat_att?: number | null
          pat_made?: number | null
          pat_missed?: number | null
          player_id?: string
          ppg?: number | null
          racr?: number | null
          receiving_air_yards?: number | null
          receiving_epa?: number | null
          receiving_first_downs?: number | null
          receiving_tds?: number | null
          receiving_yards?: number | null
          receiving_yards_after_catch?: number | null
          recent_team?: string | null
          receptions?: number | null
          rushing_attempts?: number | null
          rushing_epa?: number | null
          rushing_first_downs?: number | null
          rushing_tds?: number | null
          rushing_yards?: number | null
          sack_yards_lost?: number | null
          sacks_suffered?: number | null
          season?: number
          st_snaps?: number | null
          target_share?: number | null
          targets?: number | null
          total_points?: number | null
          total_snaps?: number | null
          two_point_pass?: number | null
          two_point_rush_rec?: number | null
          updated_at?: string
          wopr?: number | null
        }
        Relationships: [
          {
            foreignKeyName: "nfl_stats_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      nfl_weekly_stats: {
        Row: {
          air_yards_share: number | null
          completions: number | null
          created_at: string
          fg_att: number | null
          fg_made_0_39: number | null
          fg_made_40_49: number | null
          fg_made_50_plus: number | null
          fg_missed: number | null
          fumbles_lost: number | null
          game_date: string | null
          game_id: string | null
          gsis_id: string | null
          id: string
          interceptions: number | null
          offense_pct: number | null
          offense_snaps: number | null
          opponent_team: string | null
          passing_air_yards: number | null
          passing_attempts: number | null
          passing_epa: number | null
          passing_first_downs: number | null
          passing_tds: number | null
          passing_yards: number | null
          passing_yards_after_catch: number | null
          pat_att: number | null
          pat_made: number | null
          pat_missed: number | null
          player_id: string
          racr: number | null
          receiving_air_yards: number | null
          receiving_epa: number | null
          receiving_first_downs: number | null
          receiving_tds: number | null
          receiving_yards: number | null
          receiving_yards_after_catch: number | null
          receptions: number | null
          rushing_attempts: number | null
          rushing_epa: number | null
          rushing_first_downs: number | null
          rushing_tds: number | null
          rushing_yards: number | null
          sack_yards_lost: number | null
          sacks_suffered: number | null
          season: number
          season_type: string
          target_share: number | null
          targets: number | null
          team: string | null
          total_points: number | null
          two_point_pass: number | null
          two_point_rush_rec: number | null
          updated_at: string
          week: number
          wopr: number | null
        }
        Insert: {
          air_yards_share?: number | null
          completions?: number | null
          created_at?: string
          fg_att?: number | null
          fg_made_0_39?: number | null
          fg_made_40_49?: number | null
          fg_made_50_plus?: number | null
          fg_missed?: number | null
          fumbles_lost?: number | null
          game_date?: string | null
          game_id?: string | null
          gsis_id?: string | null
          id?: string
          interceptions?: number | null
          offense_pct?: number | null
          offense_snaps?: number | null
          opponent_team?: string | null
          passing_air_yards?: number | null
          passing_attempts?: number | null
          passing_epa?: number | null
          passing_first_downs?: number | null
          passing_tds?: number | null
          passing_yards?: number | null
          passing_yards_after_catch?: number | null
          pat_att?: number | null
          pat_made?: number | null
          pat_missed?: number | null
          player_id: string
          racr?: number | null
          receiving_air_yards?: number | null
          receiving_epa?: number | null
          receiving_first_downs?: number | null
          receiving_tds?: number | null
          receiving_yards?: number | null
          receiving_yards_after_catch?: number | null
          receptions?: number | null
          rushing_attempts?: number | null
          rushing_epa?: number | null
          rushing_first_downs?: number | null
          rushing_tds?: number | null
          rushing_yards?: number | null
          sack_yards_lost?: number | null
          sacks_suffered?: number | null
          season: number
          season_type: string
          target_share?: number | null
          targets?: number | null
          team?: string | null
          total_points?: number | null
          two_point_pass?: number | null
          two_point_rush_rec?: number | null
          updated_at?: string
          week: number
          wopr?: number | null
        }
        Update: {
          air_yards_share?: number | null
          completions?: number | null
          created_at?: string
          fg_att?: number | null
          fg_made_0_39?: number | null
          fg_made_40_49?: number | null
          fg_made_50_plus?: number | null
          fg_missed?: number | null
          fumbles_lost?: number | null
          game_date?: string | null
          game_id?: string | null
          gsis_id?: string | null
          id?: string
          interceptions?: number | null
          offense_pct?: number | null
          offense_snaps?: number | null
          opponent_team?: string | null
          passing_air_yards?: number | null
          passing_attempts?: number | null
          passing_epa?: number | null
          passing_first_downs?: number | null
          passing_tds?: number | null
          passing_yards?: number | null
          passing_yards_after_catch?: number | null
          pat_att?: number | null
          pat_made?: number | null
          pat_missed?: number | null
          player_id?: string
          racr?: number | null
          receiving_air_yards?: number | null
          receiving_epa?: number | null
          receiving_first_downs?: number | null
          receiving_tds?: number | null
          receiving_yards?: number | null
          receiving_yards_after_catch?: number | null
          receptions?: number | null
          rushing_attempts?: number | null
          rushing_epa?: number | null
          rushing_first_downs?: number | null
          rushing_tds?: number | null
          rushing_yards?: number | null
          sack_yards_lost?: number | null
          sacks_suffered?: number | null
          season?: number
          season_type?: string
          target_share?: number | null
          targets?: number | null
          team?: string | null
          total_points?: number | null
          two_point_pass?: number | null
          two_point_rush_rec?: number | null
          updated_at?: string
          week?: number
          wopr?: number | null
        }
        Relationships: [
          {
            foreignKeyName: "nfl_weekly_stats_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      nfl_team_volume: {
        Row: {
          created_at: string
          dropbacks: number
          epa_plays: number
          epa_total: number
          games: number
          id: string
          neutral_dropbacks: number
          neutral_pass_attempts: number
          neutral_plays: number
          neutral_rush_attempts: number
          pass_attempts: number
          pass_epa_plays: number
          pass_epa_total: number
          passing_yards: number
          plays: number
          rush_attempts: number
          rush_epa_plays: number
          rush_epa_total: number
          rushing_yards: number
          sacks: number
          season: number
          season_type: string
          success_plays: number
          team: string
          updated_at: string
        }
        Insert: {
          created_at?: string
          dropbacks?: number
          epa_plays?: number
          epa_total?: number
          games?: number
          id?: string
          neutral_dropbacks?: number
          neutral_pass_attempts?: number
          neutral_plays?: number
          neutral_rush_attempts?: number
          pass_attempts?: number
          pass_epa_plays?: number
          pass_epa_total?: number
          passing_yards?: number
          plays?: number
          rush_attempts?: number
          rush_epa_plays?: number
          rush_epa_total?: number
          rushing_yards?: number
          sacks?: number
          season: number
          season_type?: string
          success_plays?: number
          team: string
          updated_at?: string
        }
        Update: {
          created_at?: string
          dropbacks?: number
          epa_plays?: number
          epa_total?: number
          games?: number
          id?: string
          neutral_dropbacks?: number
          neutral_pass_attempts?: number
          neutral_plays?: number
          neutral_rush_attempts?: number
          pass_attempts?: number
          pass_epa_plays?: number
          pass_epa_total?: number
          passing_yards?: number
          plays?: number
          rush_attempts?: number
          rush_epa_plays?: number
          rush_epa_total?: number
          rushing_yards?: number
          sacks?: number
          season?: number
          season_type?: string
          success_plays?: number
          team?: string
          updated_at?: string
        }
        Relationships: []
      }
      nfl_team_weekly_volume: {
        Row: {
          created_at: string
          dropbacks: number
          epa_plays: number
          epa_total: number
          game_date: string | null
          game_id: string | null
          id: string
          neutral_dropbacks: number
          neutral_pass_attempts: number
          neutral_plays: number
          neutral_rush_attempts: number
          opponent_team: string | null
          pass_attempts: number
          pass_epa_plays: number
          pass_epa_total: number
          passing_yards: number
          plays: number
          rush_attempts: number
          rush_epa_plays: number
          rush_epa_total: number
          rushing_yards: number
          sacks: number
          season: number
          season_type: string
          success_plays: number
          team: string
          updated_at: string
          week: number
        }
        Insert: {
          created_at?: string
          dropbacks?: number
          epa_plays?: number
          epa_total?: number
          game_date?: string | null
          game_id?: string | null
          id?: string
          neutral_dropbacks?: number
          neutral_pass_attempts?: number
          neutral_plays?: number
          neutral_rush_attempts?: number
          opponent_team?: string | null
          pass_attempts?: number
          pass_epa_plays?: number
          pass_epa_total?: number
          passing_yards?: number
          plays?: number
          rush_attempts?: number
          rush_epa_plays?: number
          rush_epa_total?: number
          rushing_yards?: number
          sacks?: number
          season: number
          season_type?: string
          success_plays?: number
          team: string
          updated_at?: string
          week: number
        }
        Update: {
          created_at?: string
          dropbacks?: number
          epa_plays?: number
          epa_total?: number
          game_date?: string | null
          game_id?: string | null
          id?: string
          neutral_dropbacks?: number
          neutral_pass_attempts?: number
          neutral_plays?: number
          neutral_rush_attempts?: number
          opponent_team?: string | null
          pass_attempts?: number
          pass_epa_plays?: number
          pass_epa_total?: number
          passing_yards?: number
          plays?: number
          rush_attempts?: number
          rush_epa_plays?: number
          rush_epa_total?: number
          rushing_yards?: number
          sacks?: number
          season?: number
          season_type?: string
          success_plays?: number
          team?: string
          updated_at?: string
          week?: number
        }
        Relationships: []
      }
      password_reset_tokens: {
        Row: {
          consumed_at: string | null
          created_at: string
          created_by: string | null
          expires_at: string
          token_hash: string
          user_id: string
        }
        Insert: {
          consumed_at?: string | null
          created_at?: string
          created_by?: string | null
          expires_at: string
          token_hash: string
          user_id: string
        }
        Update: {
          consumed_at?: string | null
          created_at?: string
          created_by?: string | null
          expires_at?: string
          token_hash?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "password_reset_tokens_created_by_fkey"
            columns: ["created_by"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "password_reset_tokens_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      pickem_picks: {
        Row: {
          created_at: string
          game_id: number
          league_id: number
          picked_team_id: number
          season: number
          updated_at: string
          user_id: string
          week: number
        }
        Insert: {
          created_at?: string
          game_id: number
          league_id: number
          picked_team_id: number
          season: number
          updated_at?: string
          user_id: string
          week: number
        }
        Update: {
          created_at?: string
          game_id?: number
          league_id?: number
          picked_team_id?: number
          season?: number
          updated_at?: string
          user_id?: string
          week?: number
        }
        Relationships: [
          {
            foreignKeyName: "pickem_picks_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      pickem_players: {
        Row: {
          created_at: string
          display_name: string
          league_id: number
          updated_at: string
          user_id: string
        }
        Insert: {
          created_at?: string
          display_name: string
          league_id: number
          updated_at?: string
          user_id: string
        }
        Update: {
          created_at?: string
          display_name?: string
          league_id?: number
          updated_at?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "pickem_players_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      player_contracts: {
        Row: {
          apy: number | null
          apy_cap_pct: number | null
          created_at: string
          guaranteed: number | null
          id: string
          player_id: string
          position: string
          updated_at: string
          value: number | null
          year_signed: number
          years: number | null
        }
        Insert: {
          apy?: number | null
          apy_cap_pct?: number | null
          created_at?: string
          guaranteed?: number | null
          id?: string
          player_id: string
          position: string
          updated_at?: string
          value?: number | null
          year_signed: number
          years?: number | null
        }
        Update: {
          apy?: number | null
          apy_cap_pct?: number | null
          created_at?: string
          guaranteed?: number | null
          id?: string
          player_id?: string
          position?: string
          updated_at?: string
          value?: number | null
          year_signed?: number
          years?: number | null
        }
        Relationships: [
          {
            foreignKeyName: "player_contracts_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      player_projections: {
        Row: {
          created_at: string
          id: string
          player_id: string
          projected_games: number | null
          projected_ppg: number
          projection_method: string
          season: number
          updated_at: string
        }
        Insert: {
          created_at?: string
          id?: string
          player_id: string
          projected_games?: number | null
          projected_ppg: number
          projection_method: string
          season: number
          updated_at?: string
        }
        Update: {
          created_at?: string
          id?: string
          player_id?: string
          projected_games?: number | null
          projected_ppg?: number
          projection_method?: string
          season?: number
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "player_projections_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      player_stats: {
        Row: {
          created_at: string
          games_played: number | null
          h1_games: number | null
          h1_snaps: number | null
          h2_games: number | null
          h2_snaps: number | null
          id: string
          player_id: string
          ppg: number | null
          pps: number | null
          season: number
          snaps: number | null
          total_points: number | null
          updated_at: string
        }
        Insert: {
          created_at?: string
          games_played?: number | null
          h1_games?: number | null
          h1_snaps?: number | null
          h2_games?: number | null
          h2_snaps?: number | null
          id?: string
          player_id: string
          ppg?: number | null
          pps?: number | null
          season: number
          snaps?: number | null
          total_points?: number | null
          updated_at?: string
        }
        Update: {
          created_at?: string
          games_played?: number | null
          h1_games?: number | null
          h1_snaps?: number | null
          h2_games?: number | null
          h2_snaps?: number | null
          id?: string
          player_id?: string
          ppg?: number | null
          pps?: number | null
          season?: number
          snaps?: number | null
          total_points?: number | null
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "player_stats_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      players: {
        Row: {
          birth_date: string | null
          created_at: string
          gsis_id: string | null
          id: string
          is_college: boolean
          name: string
          nfl_team: string | null
          nflverse_birth_date: string | null
          ottoneu_id: number
          position: string | null
          updated_at: string
        }
        Insert: {
          birth_date?: string | null
          created_at?: string
          gsis_id?: string | null
          id?: string
          is_college?: boolean
          name: string
          nfl_team?: string | null
          nflverse_birth_date?: string | null
          ottoneu_id: number
          position?: string | null
          updated_at?: string
        }
        Update: {
          birth_date?: string | null
          created_at?: string
          gsis_id?: string | null
          id?: string
          is_college?: boolean
          name?: string
          nfl_team?: string | null
          nflverse_birth_date?: string | null
          ottoneu_id?: number
          position?: string | null
          updated_at?: string
        }
        Relationships: []
      }
      projection_models: {
        Row: {
          config: Json
          created_at: string
          description: string | null
          features: Json
          id: string
          is_active: boolean | null
          is_baseline: boolean | null
          name: string
          version: number
        }
        Insert: {
          config?: Json
          created_at?: string
          description?: string | null
          features?: Json
          id?: string
          is_active?: boolean | null
          is_baseline?: boolean | null
          name: string
          version?: number
        }
        Update: {
          config?: Json
          created_at?: string
          description?: string | null
          features?: Json
          id?: string
          is_active?: boolean | null
          is_baseline?: boolean | null
          name?: string
          version?: number
        }
        Relationships: []
      }
      scraper_jobs: {
        Row: {
          attempts: number
          batch_id: string | null
          completed_at: string | null
          created_at: string
          depends_on: string | null
          id: string
          last_error: string | null
          max_attempts: number
          params: Json
          priority: number
          started_at: string | null
          status: string
          task_type: string
        }
        Insert: {
          attempts?: number
          batch_id?: string | null
          completed_at?: string | null
          created_at?: string
          depends_on?: string | null
          id?: string
          last_error?: string | null
          max_attempts?: number
          params?: Json
          priority?: number
          started_at?: string | null
          status?: string
          task_type: string
        }
        Update: {
          attempts?: number
          batch_id?: string | null
          completed_at?: string | null
          created_at?: string
          depends_on?: string | null
          id?: string
          last_error?: string | null
          max_attempts?: number
          params?: Json
          priority?: number
          started_at?: string | null
          status?: string
          task_type?: string
        }
        Relationships: [
          {
            foreignKeyName: "scraper_jobs_depends_on_fkey"
            columns: ["depends_on"]
            isOneToOne: false
            referencedRelation: "scraper_jobs"
            referencedColumns: ["id"]
          },
        ]
      }
      surplus_adjustments: {
        Row: {
          adjustment: number
          created_at: string
          id: string
          league_id: number
          notes: string | null
          player_id: string
          updated_at: string
          user_id: string
        }
        Insert: {
          adjustment?: number
          created_at?: string
          id?: string
          league_id: number
          notes?: string | null
          player_id: string
          updated_at?: string
          user_id: string
        }
        Update: {
          adjustment?: number
          created_at?: string
          id?: string
          league_id?: number
          notes?: string | null
          player_id?: string
          updated_at?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "surplus_adjustments_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "surplus_adjustments_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      ngs_passing: {
        Row: {
          aggressiveness: number | null
          attempts: number
          avg_air_yards_differential: number | null
          avg_air_yards_to_sticks: number | null
          avg_completed_air_yards: number | null
          avg_intended_air_yards: number | null
          avg_time_to_throw: number | null
          completion_pct_above_expectation: number | null
          created_at: string
          expected_completion_pct: number | null
          id: string
          max_completed_air_distance: number | null
          passer_rating: number | null
          player_id: string
          season: number
          updated_at: string
        }
        Insert: {
          aggressiveness?: number | null
          attempts?: number
          avg_air_yards_differential?: number | null
          avg_air_yards_to_sticks?: number | null
          avg_completed_air_yards?: number | null
          avg_intended_air_yards?: number | null
          avg_time_to_throw?: number | null
          completion_pct_above_expectation?: number | null
          created_at?: string
          expected_completion_pct?: number | null
          id?: string
          max_completed_air_distance?: number | null
          passer_rating?: number | null
          player_id: string
          season: number
          updated_at?: string
        }
        Update: {
          aggressiveness?: number | null
          attempts?: number
          avg_air_yards_differential?: number | null
          avg_air_yards_to_sticks?: number | null
          avg_completed_air_yards?: number | null
          avg_intended_air_yards?: number | null
          avg_time_to_throw?: number | null
          completion_pct_above_expectation?: number | null
          created_at?: string
          expected_completion_pct?: number | null
          id?: string
          max_completed_air_distance?: number | null
          passer_rating?: number | null
          player_id?: string
          season?: number
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "ngs_passing_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: true
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      red_zone_usage: {
        Row: {
          created_at: string
          gz_carries: number
          gz_targets: number
          id: string
          player_id: string
          rz_carries: number
          rz_pass_attempts: number
          rz_targets: number
          season: number
          updated_at: string
        }
        Insert: {
          created_at?: string
          gz_carries?: number
          gz_targets?: number
          id?: string
          player_id: string
          rz_carries?: number
          rz_pass_attempts?: number
          rz_targets?: number
          season: number
          updated_at?: string
        }
        Update: {
          created_at?: string
          gz_carries?: number
          gz_targets?: number
          id?: string
          player_id?: string
          rz_carries?: number
          rz_pass_attempts?: number
          rz_targets?: number
          season?: number
          updated_at?: string
        }
        Relationships: [
          {
            foreignKeyName: "red_zone_usage_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: true
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      team_coaching: {
        Row: {
          coach_tenure_years: number
          created_at: string
          head_coach: string
          head_coach_changed: boolean | null
          id: string
          season: number
          team: string
          updated_at: string
        }
        Insert: {
          coach_tenure_years: number
          created_at?: string
          head_coach: string
          head_coach_changed?: boolean | null
          id?: string
          season: number
          team: string
          updated_at?: string
        }
        Update: {
          coach_tenure_years?: number
          created_at?: string
          head_coach?: string
          head_coach_changed?: boolean | null
          id?: string
          season?: number
          team?: string
          updated_at?: string
        }
        Relationships: []
      }
      team_icons: {
        Row: {
          content_type: string
          created_at: string
          image_data: string
          league_id: number
          team_name: string
          updated_at: string
          updated_by: string | null
        }
        Insert: {
          content_type: string
          created_at?: string
          image_data: string
          league_id: number
          team_name: string
          updated_at?: string
          updated_by?: string | null
        }
        Update: {
          content_type?: string
          created_at?: string
          image_data?: string
          league_id?: number
          team_name?: string
          updated_at?: string
          updated_by?: string | null
        }
        Relationships: [
          {
            foreignKeyName: "team_icons_updated_by_fkey"
            columns: ["updated_by"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      team_vegas_lines: {
        Row: {
          created_at: string
          id: string
          implied_total: number | null
          season: number
          team: string
          updated_at: string
          win_total: number | null
        }
        Insert: {
          created_at?: string
          id?: string
          implied_total?: number | null
          season: number
          team: string
          updated_at?: string
          win_total?: number | null
        }
        Update: {
          created_at?: string
          id?: string
          implied_total?: number | null
          season?: number
          team?: string
          updated_at?: string
          win_total?: number | null
        }
        Relationships: []
      }
      trade_assets: {
        Row: {
          amount: number
          asset_key: string
          asset_type: string
          from_team_id: number | null
          from_team_name: string
          is_college: boolean | null
          league_id: number
          nfl_team: string | null
          ottoneu_id: number | null
          player_id: string | null
          player_name: string | null
          position: string | null
          scraped_at: string
          to_team_id: number | null
          to_team_name: string
          trade_id: number
        }
        Insert: {
          amount: number
          asset_key: string
          asset_type: string
          from_team_id?: number | null
          from_team_name: string
          is_college?: boolean | null
          league_id: number
          nfl_team?: string | null
          ottoneu_id?: number | null
          player_id?: string | null
          player_name?: string | null
          position?: string | null
          scraped_at?: string
          to_team_id?: number | null
          to_team_name: string
          trade_id: number
        }
        Update: {
          amount?: number
          asset_key?: string
          asset_type?: string
          from_team_id?: number | null
          from_team_name?: string
          is_college?: boolean | null
          league_id?: number
          nfl_team?: string | null
          ottoneu_id?: number | null
          player_id?: string | null
          player_name?: string | null
          position?: string | null
          scraped_at?: string
          to_team_id?: number | null
          to_team_name?: string
          trade_id?: number
        }
        Relationships: [
          {
            foreignKeyName: "trade_assets_league_id_trade_id_fkey"
            columns: ["league_id", "trade_id"]
            isOneToOne: false
            referencedRelation: "trades"
            referencedColumns: ["league_id", "trade_id"]
          },
          {
            foreignKeyName: "trade_assets_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      trades: {
        Row: {
          accepted_at: string
          approve_votes: number | null
          first_seen_at: string
          league_id: number
          offered_by_team_id: number | null
          offered_by_team_name: string
          offered_to_team_id: number | null
          offered_to_team_name: string
          processed_at: string | null
          scraped_at: string
          season: number
          status: string
          status_label: string | null
          trade_id: number
          veto_votes: number | null
        }
        Insert: {
          accepted_at: string
          approve_votes?: number | null
          first_seen_at?: string
          league_id: number
          offered_by_team_id?: number | null
          offered_by_team_name: string
          offered_to_team_id?: number | null
          offered_to_team_name: string
          processed_at?: string | null
          scraped_at?: string
          season: number
          status: string
          status_label?: string | null
          trade_id: number
          veto_votes?: number | null
        }
        Update: {
          accepted_at?: string
          approve_votes?: number | null
          first_seen_at?: string
          league_id?: number
          offered_by_team_id?: number | null
          offered_by_team_name?: string
          offered_to_team_id?: number | null
          offered_to_team_name?: string
          processed_at?: string | null
          scraped_at?: string
          season?: number
          status?: string
          status_label?: string | null
          trade_id?: number
          veto_votes?: number | null
        }
        Relationships: []
      }
      transactions: {
        Row: {
          from_team: string | null
          id: string
          league_id: number
          player_id: string
          raw_description: string | null
          salary: number | null
          scraped_at: string
          season: number
          team_name: string | null
          transaction_date: string | null
          transaction_type: string
        }
        Insert: {
          from_team?: string | null
          id?: string
          league_id: number
          player_id: string
          raw_description?: string | null
          salary?: number | null
          scraped_at?: string
          season: number
          team_name?: string | null
          transaction_date?: string | null
          transaction_type: string
        }
        Update: {
          from_team?: string | null
          id?: string
          league_id?: number
          player_id?: string
          raw_description?: string | null
          salary?: number | null
          scraped_at?: string
          season?: number
          team_name?: string | null
          transaction_date?: string | null
          transaction_type?: string
        }
        Relationships: [
          {
            foreignKeyName: "transactions_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      weekly_projections: {
        Row: {
          actual_points: number | null
          actual_stats: Json | null
          game_date: string | null
          id: string
          opponent: string | null
          player_id: string
          projected_at: string
          projected_points: number | null
          projected_stats: Json | null
          season: number
          source: string
          updated_at: string
          week: number
        }
        Insert: {
          actual_points?: number | null
          actual_stats?: Json | null
          game_date?: string | null
          id?: string
          opponent?: string | null
          player_id: string
          projected_at?: string
          projected_points?: number | null
          projected_stats?: Json | null
          season: number
          source?: string
          updated_at?: string
          week: number
        }
        Update: {
          actual_points?: number | null
          actual_stats?: Json | null
          game_date?: string | null
          id?: string
          opponent?: string | null
          player_id?: string
          projected_at?: string
          projected_points?: number | null
          projected_stats?: Json | null
          season?: number
          source?: string
          updated_at?: string
          week?: number
        }
        Relationships: [
          {
            foreignKeyName: "weekly_projections_player_id_fkey"
            columns: ["player_id"]
            isOneToOne: false
            referencedRelation: "players"
            referencedColumns: ["id"]
          },
        ]
      }
      oauth_authorization_codes: {
        Row: {
          client_id: string
          code_challenge: string
          code_hash: string
          consumed_at: string | null
          created_at: string
          expires_at: string
          redirect_uri: string
          scope: string
          user_id: string
        }
        Insert: {
          client_id: string
          code_challenge: string
          code_hash: string
          consumed_at?: string | null
          created_at?: string
          expires_at: string
          redirect_uri: string
          scope: string
          user_id: string
        }
        Update: {
          client_id?: string
          code_challenge?: string
          code_hash?: string
          consumed_at?: string | null
          created_at?: string
          expires_at?: string
          redirect_uri?: string
          scope?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "oauth_authorization_codes_client_id_fkey"
            columns: ["client_id"]
            isOneToOne: false
            referencedRelation: "oauth_clients"
            referencedColumns: ["client_id"]
          },
          {
            foreignKeyName: "oauth_authorization_codes_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      oauth_clients: {
        Row: {
          client_id: string
          client_name: string
          client_secret_hash: string | null
          created_at: string
          grant_types: string[]
          id: string
          redirect_uris: string[]
          scope: string
        }
        Insert: {
          client_id: string
          client_name: string
          client_secret_hash?: string | null
          created_at?: string
          grant_types?: string[]
          id?: string
          redirect_uris: string[]
          scope?: string
        }
        Update: {
          client_id?: string
          client_name?: string
          client_secret_hash?: string | null
          created_at?: string
          grant_types?: string[]
          id?: string
          redirect_uris?: string[]
          scope?: string
        }
        Relationships: []
      }
      oauth_refresh_tokens: {
        Row: {
          client_id: string
          created_at: string
          expires_at: string
          revoked_at: string | null
          scope: string
          token_hash: string
          user_id: string
        }
        Insert: {
          client_id: string
          created_at?: string
          expires_at: string
          revoked_at?: string | null
          scope: string
          token_hash: string
          user_id: string
        }
        Update: {
          client_id?: string
          created_at?: string
          expires_at?: string
          revoked_at?: string | null
          scope?: string
          token_hash?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "oauth_refresh_tokens_client_id_fkey"
            columns: ["client_id"]
            isOneToOne: false
            referencedRelation: "oauth_clients"
            referencedColumns: ["client_id"]
          },
          {
            foreignKeyName: "oauth_refresh_tokens_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      power_ranking_ballots: {
        Row: {
          created_at: string
          id: string
          league_id: number
          season: number
          submitted_at: string | null
          updated_at: string
          user_id: string
          voter_kind: string
          week: number
        }
        Insert: {
          created_at?: string
          id?: string
          league_id: number
          season: number
          submitted_at?: string | null
          updated_at?: string
          user_id: string
          voter_kind?: string
          week: number
        }
        Update: {
          created_at?: string
          id?: string
          league_id?: number
          season?: number
          submitted_at?: string | null
          updated_at?: string
          user_id?: string
          voter_kind?: string
          week?: number
        }
        Relationships: [
          {
            foreignKeyName: "power_ranking_ballots_user_id_fkey"
            columns: ["user_id"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      power_ranking_entries: {
        Row: {
          ballot_id: string
          note: string | null
          prep_note: string | null
          rank: number
          team_name: string
        }
        Insert: {
          ballot_id: string
          note?: string | null
          prep_note?: string | null
          rank: number
          team_name: string
        }
        Update: {
          ballot_id?: string
          note?: string | null
          prep_note?: string | null
          rank?: number
          team_name?: string
        }
        Relationships: [
          {
            foreignKeyName: "power_ranking_entries_ballot_id_fkey"
            columns: ["ballot_id"]
            isOneToOne: false
            referencedRelation: "power_ranking_ballots"
            referencedColumns: ["id"]
          },
        ]
      }
      power_ranking_publications: {
        Row: {
          held: boolean
          league_id: number
          published_at: string | null
          season: number
          updated_at: string
          updated_by: string | null
          week: number
        }
        Insert: {
          held?: boolean
          league_id: number
          published_at?: string | null
          season: number
          updated_at?: string
          updated_by?: string | null
          week: number
        }
        Update: {
          held?: boolean
          league_id?: number
          published_at?: string | null
          season?: number
          updated_at?: string
          updated_by?: string | null
          week?: number
        }
        Relationships: [
          {
            foreignKeyName: "power_ranking_publications_updated_by_fkey"
            columns: ["updated_by"]
            isOneToOne: false
            referencedRelation: "users"
            referencedColumns: ["id"]
          },
        ]
      }
      users: {
        Row: {
          access_requested_at: string | null
          created_at: string
          email: string
          has_projections_access: boolean
          id: string
          is_admin: boolean
          is_podcaster: boolean
          password_hash: string
          password_reset_requested_at: string | null
          team_name: string | null
          updated_at: string
        }
        Insert: {
          access_requested_at?: string | null
          created_at?: string
          email: string
          has_projections_access?: boolean
          id?: string
          is_admin?: boolean
          is_podcaster?: boolean
          password_hash: string
          password_reset_requested_at?: string | null
          team_name?: string | null
          updated_at?: string
        }
        Update: {
          access_requested_at?: string | null
          created_at?: string
          email?: string
          has_projections_access?: boolean
          id?: string
          is_admin?: boolean
          is_podcaster?: boolean
          password_hash?: string
          password_reset_requested_at?: string | null
          team_name?: string | null
          updated_at?: string
        }
        Relationships: []
      }
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      [_ in never]: never
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
}

type DatabaseWithoutInternals = Omit<Database, "__InternalSupabase">

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, "public">]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] &
        DefaultSchema["Views"])
    ? (DefaultSchema["Tables"] &
        DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R
      }
      ? R
      : never
    : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I
      }
      ? I
      : never
    : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U
      }
      ? U
      : never
    : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never = never,
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
    ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
    : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never = never,
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
    ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
    : never

export const Constants = {
  public: {
    Enums: {},
  },
} as const
