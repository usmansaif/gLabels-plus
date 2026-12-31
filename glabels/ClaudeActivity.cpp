//  ClaudeActivity.cpp
//
//  Copyright (C) 2026  gLabels Plus contributors
//
//  This file is part of gLabels-qt.
//
//  gLabels-qt is free software: you can redistribute it and/or modify
//  it under the terms of the GNU General Public License as published by
//  the Free Software Foundation, either version 3 of the License, or
//  (at your option) any later version.
//
//  gLabels-qt is distributed in the hope that it will be useful,
//  but WITHOUT ANY WARRANTY; without even the implied warranty of
//  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
//  GNU General Public License for more details.
//
//  You should have received a copy of the GNU General Public License
//  along with gLabels-qt.  If not, see <http://www.gnu.org/licenses/>.
//

#include "ClaudeActivity.hpp"

#include <QEvent>
#include <QHBoxLayout>
#include <QLabel>
#include <QPainter>
#include <QStyle>


namespace
{
        const QColor claudeOrange( 0xd9, 0x77, 0x57 );


        ///
        /// Paints its own background, so turning it doesn't repaint the label below
        ///
        class Spinner : public QWidget
        {
        public:
                explicit Spinner( QPalette::ColorRole background )
                        : mBackground( background )
                {
                        setAttribute( Qt::WA_OpaquePaintEvent );
                        setFixedSize( 16, 16 );
                }

        protected:
                void showEvent( QShowEvent* ) override
                {
                        // Stands still when the desktop has animations turned off
                        if ( style()->styleHint( QStyle::SH_Widget_Animation_Duration, nullptr, this ) > 0 )
                        {
                                mTimerId = mTimerId ? mTimerId : startTimer( 40 );
                        }
                }

                void hideEvent( QHideEvent* ) override
                {
                        if ( mTimerId )
                        {
                                killTimer( mTimerId );
                                mTimerId = 0;
                        }
                }

                void timerEvent( QTimerEvent* ) override
                {
                        mAngle = ( mAngle + 14 ) % 360;
                        update();
                }

                void paintEvent( QPaintEvent* ) override
                {
                        QPainter painter( this );
                        painter.fillRect( rect(), palette().color( mBackground ) );
                        painter.setRenderHint( QPainter::Antialiasing );
                        const QRectF circle = QRectF( rect() ).adjusted( 2, 2, -2, -2 );
                        QColor track = claudeOrange;
                        track.setAlpha( 60 );
                        painter.setPen( QPen( track, 2 ) );
                        painter.drawEllipse( circle );
                        painter.setPen( QPen( claudeOrange, 2, Qt::SolidLine, Qt::RoundCap ) );
                        painter.drawArc( circle, -mAngle * 16, 100 * 16 );
                }

        private:
                QPalette::ColorRole mBackground;
                int                 mAngle = 0;
                int                 mTimerId = 0;
        };
}


namespace glabels
{

        ClaudeActivity::ClaudeActivity( Style style, QWidget* parent )
                : QFrame( parent ), mStyle( style )
        {
                setObjectName( "claudeActivity" );
                mSpinner = new Spinner( style == Floating ? QPalette::Base : QPalette::Window );
                mText = new QLabel;
                mText->setTextFormat( Qt::PlainText );
                mTime = new QLabel;
                mTime->setForegroundRole( QPalette::PlaceholderText );

                auto* layout = new QHBoxLayout( this );
                layout->setSpacing( 8 );
                layout->addWidget( mSpinner );
                layout->addWidget( mText, 1 );
                layout->addWidget( mTime );

                if ( style == Floating )
                {
                        layout->setContentsMargins( 12, 6, 12, 6 );
                        setStyleSheet( "QFrame#claudeActivity { background: palette(base); "
                                       "border: 1px solid #d97757; border-radius: 10px; }" );
                        setAttribute( Qt::WA_TransparentForMouseEvents );
                        parent->installEventFilter( this );
                }
                else
                {
                        layout->setContentsMargins( 12, 4, 12, 4 );
                        mText->setMinimumWidth( 1 );          // never widen the panel
                }

                mTimer.setInterval( 1000 );
                connect( &mTimer, &QTimer::timeout, this, &ClaudeActivity::updateTime );
                hide();
        }


        void ClaudeActivity::start( const QString& text )
        {
                mElapsed.start();
                mTimer.start();
                updateTime();
                setText( text );
                show();
                raise();
        }


        void ClaudeActivity::setText( const QString& text )
        {
                if ( mText->text() != text )
                {
                        mText->setText( text );
                        place();
                }
        }


        void ClaudeActivity::stop()
        {
                mTimer.stop();
                hide();
        }


        void ClaudeActivity::updateTime()
        {
                const qint64 seconds = mElapsed.elapsed() / 1000;
                mTime->setText( QString( "%1:%2" ).arg( seconds / 60 ).arg( seconds % 60, 2, 10, QChar( '0' ) ) );
                place();
        }


        void ClaudeActivity::place()
        {
                if ( mStyle == Floating )
                {
                        layout()->activate();
                        resize( sizeHint().boundedTo( QSize( qMax( 1, parentWidget()->width() - 16 ), sizeHint().height() ) ) );
                        move( ( parentWidget()->width() - width() ) / 2, 10 );
                }
        }


        bool ClaudeActivity::eventFilter( QObject* watched, QEvent* event )
        {
                if ( watched == parent() && event->type() == QEvent::Resize )
                {
                        place();
                }
                return QFrame::eventFilter( watched, event );
        }

}
